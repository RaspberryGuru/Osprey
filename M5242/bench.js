'use strict';
const el=id=>document.getElementById(id),now=()=>performance.now();
let result,manifest;
async function load(path,binary=false){
 const r=await fetch('/'+path);if(!r.ok)throw Error('Cannot read '+path);
 return binary?r.arrayBuffer():r.json();
}
const F=Float32Array,U=Uint32Array;
const stats=ms=>{
 const a=[...ms].sort((a,b)=>a-b),m=a.length>>1;
 return {median_ms:a.length%2?a[m]:(a[m]+a[m-1])/2,p95_ms:a[Math.ceil(.95*a.length)-1],samples_ms:ms};
};
function l2(a,b){
 PT.check(a.length===b.length,'output length');
 let d=0,s=0;for(let i=0;i<a.length;i++){d+=(a[i]-b[i])**2;s+=b[i]*b[i]}
 return Math.sqrt(d/Math.max(s,1e-60));
}
function apply(a,p){
 const out=new Float64Array(p.length);
 for(let i=0;i<p.length;i++){
   let v=a.ground[i]*p[i];
   for(let j=a.row[i];j<a.row[i+1];j++)v+=a.weight[j]*(p[i]-p[a.col[j]]);
   out[i]=v;
 }
 return out;
}
function dotRef(a,b){
 let sum=0,scale=0;
 for(let i=0;i<a.length;i++){let v=a[i]*b[i];sum+=v;scale+=Math.abs(v)}
 return x=>Math.abs(x-sum)/Math.max(scale,1e-30);
}
const fmt=v=>v===0?'—':v>=1e6?(v/1e6).toFixed(2)+' MB':v>=1000?(v/1e3).toFixed(2)+' kB':v+' B';
function status(msg){el('status').textContent=msg;console.log(msg)}
function record(section,name,t,up,down,error=0,extra={}){
 const a=stats(t);
 PT.check(Number.isFinite(error) && Number.isFinite(a.median_ms),'nonfinite '+name);
 const row={section,name,...a,upload_B:up,read_B:down,error,...extra};
 result.rows.push(row);
 const tr=el('rows').insertRow();
 const unit=v=>v.toFixed(3);
 for(const v of [section,name,fmt(up),fmt(down),unit(a.median_ms),unit(a.p95_ms),error?error.toExponential(1):'✓']){
   tr.insertCell().textContent=v;
 }
 if(error>(extra.limit??1e-5)){tr.className='fail';throw Error(name+' failed numerical gate · '+error)}
 return row;
}
function setStage(i,s){el('progress').value=i;status(s)}
async function experiment(full){
 const start=now(),count=full?31:7;
 const {machine,meta,native,shaders}=manifest,n=meta.n;
 result={version:'Osprey M5.24.2 / PT01',utc:new Date().toISOString(),mode:full?'full':'quick',machine,fixture:meta.sha256,
   browser:navigator.userAgent,isolated:crossOriginIsolated,status:'HOLD',rows:[],checks:{},pcg:[],hidden:document.hidden};
 const checks=result.checks;
 checks.rejected=await PT.test();
 PT.check(navigator.gpu,'WebGPU unavailable. Use current Chrome with hardware acceleration on localhost.');
 const ad=await navigator.gpu.requestAdapter({powerPreference:'high-performance'});
 PT.check(ad,'No WebGPU adapter. Check chrome://gpu and browser settings.');
 const info=ad.info||{},label=[info.vendor,info.architecture,info.device,info.description].filter(Boolean).join(' ')||'Unidentified';
 const software=!!(info.isFallbackAdapter||ad.isFallbackAdapter||/swiftshader|llvmpipe|software|warp\b/i.test(label));
 result.adapter={label,software,appleReported:/apple/i.test(label),maxBinding:ad.limits.maxStorageBufferBindingSize,
   maxBuffer:ad.limits.maxBufferSize,timestamps:ad.features.has('timestamp-query')};
 el('gpu').textContent=label+(software?' · software only':'');
 const dev=await ad.requestDevice();
 let gpu,deviceError;
 dev.addEventListener('uncapturederror',e=>{deviceError=e.error.message});
 dev.lost.then(v=>{if(v.reason!=='destroyed')deviceError='Device lost '+v.message});
 try{
   dev.pushErrorScope('validation');
   setStage(1,'Verifying G025 and compiling WebGPU kernels');
   const [binary,wasm,host]=await Promise.all([load('G025.bin',true),load('bridge.wasm',true),native?load('native',true):null]);
   const digest=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',binary)),v=>v.toString(16).padStart(2,'0')).join('');
   PT.check(digest===meta.sha256,'G025 checksum');
   const a={};
   for(const [key,[base,len,type]] of Object.entries(meta.arrays))a[key]=new (type==='f'?F:U)(binary,base,len);
   a.p=a.field.subarray(0,n);
   const {instance:{exports:api}}=await WebAssembly.instantiate(wasm,{env:{
     wgpuComputePassEncoderDispatchWorkgroups(token,x,y,z){
       PT.check(token===1n && gpu.pass,'unbound Blood dispatch');gpu.pass.dispatchWorkgroups(x,y,z)
     }
   }});
   api.__wasm_call_ctors?.();
   gpu=new Adapter(dev,api);
   const g=gpu,q=g.q;
   await g.init(shaders);
   const ptr=api.blood_alloc(binary.byteLength+4*n*11,16);
   PT.check(ptr>0,'WASM allocation failed');
   new Uint8Array(api.memory.buffer,ptr,binary.byteLength).set(new Uint8Array(binary));
   const args={};
   for(const [key,[base,len]] of Object.entries(meta.arrays))args[key]=[ptr+base,len];
   args.p=[args.field[0],n];
   const mem={};let addr=ptr+binary.byteLength;
   for(const k of ['x','r','z','d','ad','temp','b','gradient']){
     const size=k==='gradient'?4*n:n;
     args[k]=[addr,size];mem[k]=new F(api.memory.buffer,addr,size);addr+=4*size;
   }
   const op=['row','col','weight','ground'],params=keys=>keys.flatMap(k=>args[k]);
   const ap=params([...op,'p','temp']),gr=params(['off','edge','faces','cells','field','gradient']);
   const solve=params([...op,'inv','rhs','x','r','z','d','ad']);
   const dot=dotRef(a.p,a.p),apRef=apply(a,a.p),pcgTolerance=1e-3;
   const nativeAt=(offset,length)=>new F(host,offset*4*n,length*n);
   const verify=async()=>{
     const err=await dev.popErrorScope();if(err||deviceError)throw Error(err?.message||deviceError);
     dev.pushErrorScope('validation');
   };
   // Warmups, timing, then correctness checks outside each measured interval.
   async function group(section,cases,reps=count){
     await q.onSubmittedWorkDone();
     for(const c of cases){c.ms=[];c.err=0}
     const warm=full?3:1;
     for(let round=0;round<reps+warm;round++){
       for(let j=0;j<cases.length;j++){
         const c=cases[(j+round)%cases.length];
         const t=now();let r=c.run(round);if(r?.then)r=await r;
         const dt=now()-t;
         if(round>=warm)c.ms.push(dt);
         if(r?.reply){c.up=r.reply[6];c.down=r.reply[7];r=r.value}
         if(c.audit)c.err=Math.max(c.err,c.audit(r,round));
       }
       if(round%4===0)await new Promise(resolve=>setTimeout(resolve,0));
     }
     await verify();
     for(const c of cases){
       const row=record(section,c.name,c.ms,c.up||0,c.down||0,c.err,c.extra);
       if(c.traffic)row.logical_GB_s=c.traffic/(1e6*row.median_ms);
     }
   }
   setStage(2,'CPU controls · native and browser Blood');
   const ok=v=>PT.check(v===1,'Blood kernel failed');
   await group('CPU',[
     {name:'Wasm · self dot',run:()=>api.pt_dot(...args.p,...args.p),audit:dot},
     {name:'Wasm · matrix',run:()=>ok(api.pt_apply(...ap)),audit:()=>l2(mem.temp,apRef)},
     {name:'Wasm · gradient',run:()=>ok(api.pt_grad(...gr)),audit:()=>l2(mem.gradient,a.grad)},
     {name:'Wasm · 8 PCG',run:()=>ok(api.pt_pcg(...solve,8))}
   ],full?13:5);
   const xRef=mem.x.slice(),residual=x=>l2(apply(a,x),a.rhs);
   checks.wasmResidual8=residual(xRef);
   PT.check(Number.isFinite(checks.wasmResidual8),'Nonfinite reference');
   if(native){
     record('CPU','Native · self dot',native.dot,0,0,dot(native.dot_value));
     record('CPU','Native · matrix',native.apply,0,0,l2(nativeAt(0,1),apRef));
     record('CPU','Native · gradient',native.grad,0,0,l2(nativeAt(1,4),a.grad));
     record('CPU','Native · 8 PCG',native.pcg,0,0,l2(nativeAt(5,1),xRef),{limit:pcgTolerance});
     const triad=record('CPU','Native · triad ×4',native.triad,0,0);
     triad.logical_GB_s=48*4194304/(1e6*triad.median_ms);
     checks.nativeResidual8=residual(nativeAt(5,1));
   }
   result.setupAndCPU_ms=now()-start;
   setStage(3,'Measuring submission, transfer and memory costs');
   for(const size of (full?[1,1024,65536,n,4194304]:[1,n,4194304])){
     const f=new F(size);for(let i=0;i<size;i++)f[i]=(i%391)-190;
     const b=g.buf(f),ch=g.channel(size),tag=fmt(size*4);
     const upload=g.plan(ch,1,[[b]],[[]]),read=g.plan(ch,2,[],[[]],b),copy=g.plan(ch,3,[[b]],[[]],b);
     const trials=[{name:tag+' · write + wait',run:()=>upload([f])},{name:tag+' · read',run:()=>read(),audit:y=>l2(y,f)},
       {name:tag+' · round trip',run:()=>copy([f]),audit:y=>l2(y,f)}];
     if(size===1){
       const fence=g.plan(ch,4,[],[[]]);
       trials.unshift({name:'Empty submit + wait',run:()=>fence()});
     }
     if(size===4194304){
       const y=g.buf(size),k=g.kernel('triad',size,b,g.buf(f),y);
       const triad=g.plan(ch,5,[],[Array(4).fill(k)]);
       trials.push({name:'Triad ×4 · device',run:()=>triad(),traffic:48*size});
       await group('I/O',trials);
       const measured=await g.plan(ch,6,[],[[]],y)();
       checks.triad=l2(measured.value,f.map(x=>x*1.5));PT.check(checks.triad<=1e-6,'Triad error');
     }else await group('I/O',trials);
     g.clear();
   }
   // One signed reduction with significant cancellation, and the positive control.
   setStage(4,'Comparing products, partial sums and a single scalar');
   const signed=a.p.map((v,i)=>i%2?-v:v);
   mem.b.set(signed);
   const signedError=dotRef(a.p,signed);
   if(native)record('Dot','Native · signed',native.signed,0,0,signedError(native.signed_value));
   function reduce(left,right,size,key='tiled',partial=false){
     const list=[];
     do{
       const lanes=key==='dot'?size:Math.ceil(size/8);
       size=Math.ceil(lanes/128);
       const out=g.buf(size);list.push(g.kernel(key,lanes,left,right,out));left=out;
       if(size>1 && !partial)right=g.buf(new F(size).fill(1));
     }while(size>1&&!partial);
     return [list,left];
   }
   {
     const p=g.buf(a.p),b=g.buf(signed),ch=g.channel(n),prod=g.buf(n);
     const cases=[{name:'Wasm · signed',run:()=>api.pt_dot(...args.p,...args.b),audit:signedError}];
     const consume=v=>{if(v.length===1)return v[0];mem.temp.set(v);return api.pt_sum(args.temp[0],v.length)};
     const choices=[['Products → CPU',[[g.kernel('mul',n,p,b,prod)],prod]],['128 → CPU',reduce(p,b,n,'dot',true)],
       ['1,024 → CPU',reduce(p,b,n,'tiled',true)],['Scalar → CPU',reduce(p,b,n)],['Upload both → scalar',reduce(p,b,n)],
       ['Self dot → scalar',reduce(p,p,n)]];
     for(const [j,[name,[ops,out]]] of choices.entries()){
       const send=g.plan(ch,j+1,j===4?[[p],[b]]:[],[ops],out);
       cases.push({name,run:()=>send(j===4?[a.p,signed]:[],consume),audit:j===5?dot:signedError});
     }
     await group('Dot',cases);g.clear();
   }
   setStage(5,'Testing lossless pressure updates on the full G025 matrix');
   const matrix=()=>op.map(k=>g.buf(a[k]));
   for(const fraction of (full?[.001,.01,.1,.5]:[.01,.5])){
     const k=Math.floor(n*fraction),ids=U.from({length:k},(_,j)=>Math.floor(j*n/k)),edits=new U(k*2);
     const changed=a.p.slice();for(const i of ids)changed[i]+=1.25;
     const changedRef=apply(a,changed);
     const m=matrix(),p=g.buf(a.p),patch=g.buf(edits),y=g.buf(n);
     const sp=g.kernel('spmv',n,...m,p,y);
     const writes=m.map((b,i)=>[b,a[op[i]].constructor,a[op[i]]]);
     const values=op.map(key=>a[key]),ch=g.channel(n);
     if(fraction===.01){
       const deviceOnly=g.plan(ch,5,[],[[sp]]);
       await group('Matrix',[{name:'Resident + fence',run:()=>deviceOnly()}]);
       const output=(await g.plan(ch,6,[],[[]],y)()).value;
       checks.residentMatrix=l2(output,apRef);PT.check(checks.residentMatrix<=1e-5,'Resident matrix');
     }
     const all=g.plan(ch,1,[...writes,[p]],[[sp]],y),dense=g.plan(ch,2,[[p]],[[sp]],y);
     // Separate patch mirror. Dense trials cannot silently repair a missing patch.
     const mirror=g.buf(a.p),patchOps=[g.kernel('patch',k,patch,mirror),g.kernel('spmv',n,...m,mirror,y)];
     const diff=g.plan(ch,3,[[patch,U,null,true]],[patchOps],y);
     const input=i=>i%2?a.p:changed;
     const audit=(v,i)=>l2(v,i%2?apRef:changedRef);
     await group('Δ '+(fraction*100)+'%',[
       {name:'Full CSR + p',run:i=>all([...values,input(i)]),audit},
       {name:'Resident CSR + p',run:i=>dense([input(i)]),audit},
       {name:'Indexed patch',run:i=>diff([PT.packed(ids,input(i),edits)]),audit,extra:{updates:k}}
     ]);
     const restored=(await g.plan(ch,4,[],[[]],mirror)()).value;
     const expected=input(count+(full?3:1)-1);
     const bits=new U(expected.buffer,expected.byteOffset,expected.length); PT.check(new U(restored.buffer).every((x,i)=>x===bits[i]),'patch round trip');
     g.clear();
   }
   setStage(6,'Checking the limited pressure gradient and boundary values');
   {
     const inputs=['off','edge','faces','cells','field'].map(k=>g.buf(a[k]));
     const out=g.buf(4*n),ops=[g.kernel('gradient',n,...inputs,out)],ch=g.channel(n);
     const resident=g.plan(ch,1,[],[ops]),back=g.plan(ch,2,[],[ops],out),both=g.plan(ch,3,[[inputs[4]]],[ops],out);
     await group('Gradient',[{name:'Resident + fence',run:()=>resident()},
       {name:'Return field',run:()=>back(),audit:v=>l2(v,a.grad)},
       {name:'Update + return',run:()=>both([a.field]),audit:v=>l2(v,a.grad)}],full?15:5);
     const constant=new F(a.field.length).fill(1);
     const y=(await both([constant])).value;
     PT.check(y.every(v=>v===0),'constant field gradient');checks.constantGradient=true;
     g.clear();
   }
   setStage(7,'Verifying the 40-step duct pressure solution');
   {
     const d=await load('duct.json'),u={},buffers={};
     for(const [key,encoded] of Object.entries(d.data)){
       const buf=Uint8Array.from(atob(encoded),c=>c.charCodeAt(0)).buffer;
       u[key]=new (['row','col','edge','off'].includes(key)?U:F)(buf);
       buffers[key]=g.buf(u[key]);
     }
     const ops=d.commands.map(([key,size,keys])=>g.kernel(key,size,...keys.map(k=>buffers[k])));
     const ch=g.channel(u.r.length),send=g.plan(ch,1,[],[ops],buffers.x);
     await q.onSubmittedWorkDone();
     const t=now(),x=(await send()).value,dt=now()-t;
     checks.ductResidual=l2(apply(u,x),u.r);
     checks.ductVsDirect=l2(x,new F(Uint8Array.from(atob(d.refs.x),c=>c.charCodeAt(0)).buffer));
     checks.duct_ms=dt;
     PT.check(checks.ductResidual<=1e-4 && checks.ductVsDirect<=1e-3,'Duct convergence');
     await verify();g.clear();
   }
   setStage(8,'G025 pressure · single steps vs one resident batch');
   {
     const m=matrix(),rhs=g.buf(a.rhs),inv=g.buf(a.inv);
     function build(){
       const [x,r,z,d,ad]=Array.from({length:5},()=>g.buf(n));
       const [initial,rho]=reduce(r,z,n),start=[g.kernel('start',n,rhs,inv,x,r,z,d),...initial];
       let old=rho;
       const steps=[];
       for(let i=0;i<8;i++){
         const [dots,den]=reduce(d,ad,n),[final,next]=reduce(r,z,n);
         steps.push([g.kernel('spmv',n,...m,d,ad),...dots,g.kernel('update',n,d,ad,inv,old,den,x,r,z),
           ...final,g.kernel('direction',n,z,old,next,d)]);
         old=next;
       }
       const split=[[...start,...steps[0]],...steps.slice(1)],ch=g.channel(n);
       return {batch:g.plan(ch,1,[],[split.flat()],x),split:g.plan(ch,2,[],split,x)};
     }
     const single=build();
     let sample=null;
     const audit=x=>{sample=x;return l2(x,xRef)};
     const stages=[{name:'8 submits · 1 case',run:()=>single.split(),audit,extra:{limit:pcgTolerance}},
       {name:'1 submit · 1 case',run:()=>single.batch(),audit,extra:{limit:pcgTolerance}}];
     await group('PCG ×8',stages,full?11:3);
     const auditResidual=(x,name)=>{
       const r=residual(x);
       result.pcg.push({name,relative_residual:r});
       PT.check(Math.abs(r-checks.wasmResidual8)<=pcgTolerance*Math.max(1,checks.wasmResidual8),'PCG residual disagreement');
     };
     auditResidual(sample,'last single');
     setStage(9,'Checking throughput with independent pressure states');
     const lanes=[single,build()];
     for(const width of full?[2,4]:[2]){
       while(lanes.length<width)lanes.push(build());
       const cases=lanes.slice(0,width);
       let outputs;
       await group('PCG ×8',[{name:'In flight ×'+width,down:n*4*width,extra:{limit:pcgTolerance,cases:width},
         run:async()=>{outputs=await Promise.all(cases.map(c=>c.batch()));return outputs},
         audit:v=>Math.max(...v.map(o=>l2(o.value,xRef)))}],full?7:3);
       for(const [i,o] of outputs.entries())auditResidual(o.value,'×'+width+' lane '+(i+1));
     }
     g.clear();
   }
   await verify();
   const last=await dev.popErrorScope();if(last)throw Error(last.message);
   result.status='PASS';result.elapsed_s=(now()-start)/1000;
   const find=name=>result.rows.find(r=>r.name===name).median_ms;
   result.ratios={resident_vs_split:find('8 submits · 1 case')/find('1 submit · 1 case'),
     throughput_2_vs_1:2*find('1 submit · 1 case')/find('In flight ×2'),
     native_over_batch:native?find('Native · 8 PCG')/find('1 submit · 1 case'):null};
   if(full)result.ratios.throughput_4_vs_1=4*find('1 submit · 1 case')/find('In flight ×4');
   const ratio=v=>v?v.toFixed(2)+'×':'—';
   el('gain').textContent=ratio(result.ratios.native_over_batch);
   el('batch').textContent=ratio(result.ratios.resident_vs_split);
   el('lanes').textContent=ratio(result.ratios.throughput_2_vs_1);
   el('band').textContent=result.rows.find(r=>r.section==='I/O' && r.logical_GB_s).logical_GB_s.toFixed(1)+' GB/s';
   const caveat=software?'Software adapter. Use these timings for functional checks only.':result.hidden?'Tab was in the background. Repeat in the foreground for timing.':'Export the JSON for analysis.';
   setStage(10,'PASS · '+result.elapsed_s.toFixed(1)+' s · '+caveat);
 }finally{dev.destroy()}
}
async function run(full){
 el('rows').replaceChildren();el('progress').value=0;
 for(const k of ['gain','batch','lanes','band'])el(k).textContent='—';
 for(const k of ['save','quick','full'])el(k).disabled=true;
 try{await experiment(full)}
 catch(e){result.status='HOLD';result.reason=String(e);status('HOLD · '+e.message);console.error(e.stack)}
 finally{for(const k of ['save','quick','full'])el(k).disabled=false}
 return result;
}
el('save').onclick=()=>{
 const url=URL.createObjectURL(new Blob([JSON.stringify(result,null,2)],{type:'application/json'}));
 const link=document.createElement('a');link.download='Osprey-PT01-'+result.mode+'.json';link.href=url;link.click();
 setTimeout(()=>URL.revokeObjectURL(url),3000);
};
document.addEventListener('visibilitychange',()=>{if(result && document.hidden)result.hidden=true});
load('manifest').then(m=>{
 manifest=m;
 const h=m.machine;
 el('cpu').textContent=[h['machdep.cpu.brand_string']||h.arch,h.os,h.macOS,m.native?'Native + Wasm':'Wasm only'].filter(Boolean).join(' · ');
 for(const k of ['quick','full']){el(k).disabled=false;el(k).onclick=()=>run(k==='full')}
 status('Ready · keep this tab visible and pause competing workloads.');
}).catch(e=>status('HOLD · '+e.message));
