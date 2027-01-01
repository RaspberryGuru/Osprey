'use strict';
const F=Float32Array,U=Uint32Array,check=PT.check,clock=()=>performance.now();
function offsets(keys,n){
 const o=new U(n+1);
 for(const v of keys)o[v+1]++;
 for(let i=1;i<=n;i++)o[i]+=o[i-1];
 return o;
}
// Turn one upper triangle into row-owned gathers for parallel execution.
function hierarchy(g,data,sizes){
 const levels=[],uploads=[],refresh=[];
 for(let l=0;l<sizes.length-1;l++){
   const n=sizes[l],m=sizes[l+1],row=data[l+'off'],col=data[l+'col'],parent=data[l+'group'];
   const off=offsets(col,n),c=new U(2*col.length),index=new U(c.length);
   for(let i=0;i<=n;i++)off[i]+=row[i];
   const next=off.slice();
   for(let i=0;i<n;i++)for(let k=row[i];k<row[i+1];k++){
     const j=col[k],a=next[i]++,b=next[j]++;
     c[a]=j;c[b]=i;index[a]=index[b]=k;
   }
   const ranges=offsets(parent,m),cursor=ranges.slice(),child=new U(n);
   for(let i=0;i<n;i++)child[cursor[parent[i]]++]=i;
   const upper=g.buf(col.length),weight=g.buf(c.length),inv=g.buf(n);
   refresh.push(g.kernel('refresh',c.length,g.buf(index),upper,weight));
   uploads.push([l+'w',upper],[l+'inv',inv]);
   levels.push({A:[g.buf(off),g.buf(c),weight],inv,parent:g.buf(parent),
     ranges:g.buf(ranges),child:g.buf(child)});
 }
 const ground=g.buf(sizes[0]),factor=g.buf(sizes.at(-1)**2);
 uploads.push(['ground',ground],['factor',factor]);
 return {levels,sizes,ground,factor,uploads,refresh};
}
// Each lane owns its RHS mirror, Krylov state and multigrid scratch.
class Lane{
 constructor(g,H,data){
   this.g=g;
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
   const initial=v(),init=k('init',n,initial,x,r,d,prev,fail);
   const cycle=levels.map((l,i)=>k('down',sizes[i+1],...l.A,l.inv,l.ranges,l.child,R[i],R[i+1]));
   cycle.push(k('coarse',sizes[last],H.factor,R[last],Z[last]));
   for(let i=last-1;i>=0;i--){
     const l=levels[i];
     cycle.push(k('up',sizes[i],...l.A,l.inv,l.parent,R[i],Z[i+1],Z[i]));
   }
   const rho=dot(r,z),den=dot(d,ad),norm=dot(ad,g.buf(new F(n).fill(1))),summary=g.buf(1);
   const step=[...cycle,...rho.ops,k('direction',n,z,prev,rho.out,d),k('spmv',n,...A,d,ad),
     ...den.ops,k('advance',n,d,ad,rho.out,den.out,x,r,prev,fail)];
   const audit=[k('spmv',n,...A,x,ad),k('diff',n,rhs,ad),...norm.ops,k('report',1,norm.out,fail,summary)];
   // Do not reuse a solution, RHS or coarse factor across SIMPLE steps.
   this.blocks={};
   for(const width of [1,2,4]){
     const ops=[...Array(width).fill(step).flat(),...audit];
     this.blocks[width]=g.plan(ch,width,[],[ops],summary);
   }
   const fields=[['rhs',rhs],['p',x],['residual',initial]];
   const make=(id,entries,ops)=>{
     const plan=g.plan(ch,id,entries.map(([,buf])=>[buf]),[ops]);
     return data=>plan(entries.map(([name])=>data[name]));
   };
   this.refresh=make(10,[...H.uploads,...fields],[...H.refresh,init]);
   this.restart=make(11,fields,[init]);
   this.field=g.plan(ch,12,[],[[]],x);
   const geometry=['offset','edge','face','cell'].map(key=>g.buf(data[key]));
   for(const [name,dim] of [['gp',1],['gu',3]]){
     const a=g.buf(data.nv*dim),b=g.buf(3*n*dim);
     this[name]=g.plan(ch,20+dim,[[a]],[[k('gradient',n*dim,...geometry,a,b)]],b);
   }
 }
 async pressure(frame,a){
   const start=clock(),trace=[];
   await (frame.restart?this.restart(a):this.refresh(a));
   const refresh=clock()-start;
   let cycles=0,width=4;
   while(cycles<frame.cap){
     while(width>frame.cap-cycles)width/=2;
     const {value}=await this.blocks[width]();
     cycles+=width;
     const err=value[0]/frame.normalizer;
     check(err>=0&&Number.isFinite(err),'PCG breakdown');
     trace.push([cycles,err]);
     if(err<=frame.target)break;
     // Restart from the native true residual when FP32 rounding stalls.
     if(trace.length>=2 && err>=trace.at(-2)[1]*0.98)break;
     width=err>12*frame.target?4:err>2*frame.target?2:1;
   }
   const field=(await this.field()).value;
   return {field,cycles,trace,refresh};
 }
}
