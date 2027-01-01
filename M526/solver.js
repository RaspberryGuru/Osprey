'use strict';
const F=Float32Array,U=Uint32Array,check=PT.check,clock=()=>performance.now();
function norm2(a){let v=0;for(const x of a)v+=x*x;return v}
function relative(a,b){
 check(a.length===b.length,'wrong vector length');
 let d=0,s=0;
 for(let i=0;i<a.length;i++){d+=(a[i]-b[i])**2;s+=b[i]*b[i]}
 return Math.sqrt(d/s);
}
// Independent double-precision face traversal uses only the stored upper triangle.
function residual(data,x,b){
 const row=data['0off'],col=data['0col'],w=data['0w'],g=data['0g'];
 const ax=new Float64Array(x.length);
 for(let i=0;i<x.length;i++){
   let y=ax[i]+g[i]*x[i];
   for(let k=row[i];k<row[i+1];k++){
     const j=col[k],t=w[k]*(x[i]-x[j]); y+=t;ax[j]-=t;
   }
   ax[i]=y;
 }
 return relative(ax,b);
}
function offsets(keys,n){
 const o=new U(n+1);
 for(const v of keys)o[v+1]++;
 for(let i=1;i<=n;i++)o[i]+=o[i-1];
 return o;
}
// Turn one upper triangle into row-owned gathers for parallel execution.
function hierarchy(g,data,sizes){
 const levels=[];
 for(let l=0;l<sizes.length-1;l++){
   const n=sizes[l],m=sizes[l+1],row=data[l+'off'],col=data[l+'col'],w=data[l+'w'],parent=data[l+'group'];
   const off=offsets(col,n),c=new U(2*col.length),weight=new F(c.length);
   for(let i=0;i<=n;i++)off[i]+=row[i];
   const next=off.slice();
   for(let i=0;i<n;i++)for(let k=row[i];k<row[i+1];k++){
     const j=col[k],a=next[i]++,b=next[j]++;
     c[a]=j;c[b]=i;weight[a]=weight[b]=w[k];
   }
   const ranges=offsets(parent,m),cursor=ranges.slice(),child=new U(n);
   for(let i=0;i<n;i++)child[cursor[parent[i]]++]=i;
   levels.push({A:[g.buf(off),g.buf(c),g.buf(weight)],inv:g.buf(data[l+'inv']),parent:g.buf(parent),
     ranges:g.buf(ranges),child:g.buf(child)});
 }
 return {levels,sizes,ground:g.buf(data['0g']),inverse:g.buf(data.inverse)};
}
// Each lane owns its RHS mirror, Krylov state and multigrid scratch.
class Lane{
 constructor(g,H,meta){
   this.g=g;this.meta=meta;this.busy=false;
   const {sizes,levels}=H,n=sizes[0],last=sizes.length-1;
   const ch=this.ch=g.channel(n),k=(...args)=>g.kernel(...args),v=()=>g.buf(n);
   const rhs=this.rhs=v(),x=v(),d=v(),ad=v(),prev=g.buf(1),fail=g.buf(1);
   const R=sizes.map(n=>g.buf(n)),Z=sizes.map(n=>g.buf(n));
   const r=R[0],z=Z[0],A=[...levels[0].A,H.ground];
   const dot=(a,b)=>{
     const ops=[];let size=n;
     do{
       const lanes=Math.ceil(size/8);
       size=Math.ceil(lanes/128);
       const out=g.buf(size);
       ops.push(k('tiled',lanes,a,b,out));
       a=out;if(size>1)b=g.buf(new F(size).fill(1));
     }while(size>1);
     return {ops,out:a};
   };
   const init=k('init',n,rhs,x,r,d,prev,fail);
   const cycle=levels.map((l,i)=>k('down',sizes[i+1],...l.A,l.inv,l.ranges,l.child,R[i],R[i+1]));
   cycle.push(k('coarse',sizes[last],H.inverse,R[last],Z[last]));
   for(let i=last-1;i>=0;i--){
     const l=levels[i];
     cycle.push(k('up',sizes[i],...l.A,l.inv,l.parent,R[i],Z[i+1],Z[i]));
   }
   const rho=dot(r,z),den=dot(d,ad),norm=dot(ad,ad),summary=g.buf(1);
   const step=[...cycle,...rho.ops,k('direction',n,z,prev,rho.out,d),k('spmv',n,...A,d,ad),
     ...den.ops,k('advance',n,d,ad,rho.out,den.out,x,r,prev,fail)];
   const audit=[k('spmv',n,...A,x,ad),k('diff',n,rhs,ad),...norm.ops,k('report',1,norm.out,fail,summary)];
   this.iterate={};
   for(const width of [1,2,4]){
     const ops=[...Array(width).fill(step).flat(),...audit];
     this.iterate[width]=g.plan(ch,width,[],[ops],summary);
     if(width===4)this.start=g.plan(ch,10,[],[[init,...ops]],summary);
   }
   this.field=g.plan(ch,11,[],[[]],x);
   this.refresh=g.plan(ch,12,[[rhs]],[[]]);
   this.mirror=new U(n);this.indices=new U(Math.floor(n/10)+1);
   this.readRhs=g.plan(ch,13,[],[[]],rhs);
 }
 // Detect changes by raw FP32 bits. A known dirty list avoids the scan.
 async sync(b,ids=null){
   const bits=new U(b.buffer,b.byteOffset,b.length);
   check(b instanceof F && b.length===this.mirror.length,'RHS mismatch');
   let count=0;
   if(this.valid && ids===null){
     for(let i=0;i<bits.length;i++)if(bits[i]!==this.mirror[i]){
       this.indices[count++]=i;if(count>=this.indices.length)break;
     }
     if(!count)return {kind:'resident',bytes:0};
     if(count<=.05*b.length)ids=this.indices.subarray(0,count);
   }
   if(this.valid && ids && ids.length>0 && ids.length<=.1*b.length){
     const edits=PT.packed(ids,b,new U(2*ids.length));
     // The patch bind range must match its current count. Drop the obsolete binding.
     if(this.patchSize!==ids.length){
       if(this.patchBuffer){
         this.patchBuffer.destroy();
         this.g.pool.splice(this.g.pool.indexOf(this.patchBuffer),1);
         delete this.ch.plans[14];
       }
       const buf=this.patchBuffer=this.g.buf(edits,false);
       this.patchSize=ids.length;
       this.patch=this.g.plan(this.ch,14,[[buf,U,null,true]],[[this.g.kernel('patch',ids.length,buf,this.rhs)]]);
     }
     await this.patch([edits]);
     for(const i of ids)this.mirror[i]=bits[i];
     return {kind:'patch',bytes:edits.byteLength};
   }
   await this.refresh([b]);this.mirror.set(bits);this.valid=true;
   return {kind:'full',bytes:b.byteLength};
 }
 async solve(input,onBlock){
   check(!this.busy,'overlapping lane');this.busy=true;
   try{
     const start=clock(),tx=await this.sync(input.b),trace=[];
     const {cap,tolerance}=this.meta;
     let iterations=0,width=4,err=Infinity;
     while(iterations<cap){
       while(width>cap-iterations)width/=2;
       const run=iterations===0?this.start:this.iterate[width];
       const {value}=await run();
       iterations+=width;
       err=Math.sqrt(value[0]/input.b2);
       check(Number.isFinite(err),'PCG breakdown or nonfinite residual');
       trace.push([iterations,err]);onBlock(iterations,err);
       if(err<=tolerance)break;
       width=err>10*tolerance?4:err>2*tolerance?2:1;
     }
     check(err<=tolerance,'iteration cap reached at '+err);
     const field=(await this.field()).value;
     return {field,ms:clock()-start,iterations,trace,tx,readBytes:trace.length*4+field.byteLength};
   }finally{this.busy=false}
 }
}
