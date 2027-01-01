'use strict';
let manifest,report;
const log=s=>{el('status').textContent=s;console.log(s)};
function packet(raw){
 const len=new U(raw,0,1)[0],obj=JSON.parse(new TextDecoder().decode(new Uint8Array(raw,4,len)));
 let offset=4+len;
 const a={};
 for(const [key,[n,t]] of Object.entries(obj.arrays)){
   a[key]=new (t==='i'?U:F)(raw,offset,n);offset+=4*n;
 }
 check(offset===raw.byteLength,'Invalid packet length');
 return [obj,a];
}
async function post(url,body,stats={}){
 const r=await fetch('/'+url,{method:'POST',headers:{'X-Token':manifest.token,'X-Report':JSON.stringify(stats)},body});
 check(r.ok,r.status===409?'Session busy or expired. Stop and restart the launcher.':'HTTP '+r.status);
 return r.arrayBuffer();
}
async function run(mode){
 const policy=el('adaptive').checked?'auto':'gpu';
 const rec=report={version:'Osprey M5.27',machine:manifest.machine,fixture:manifest.fixture,
   browser:navigator.userAgent,mode,policy,utc:new Date().toISOString(),status:'RUNNING',rows:[],hidden:document.hidden};
 for(const key of ['quick','full','save','adaptive'])el(key).disabled=true;
 el('costs').hidden=true;el('results').textContent='';el('plan').textContent='Sampling native CPU and hybrid steps…';
 el('progress').value=0;el('progress').max=mode==='quick'?16:328;
 let g,dev,lane,problem,session;
 const start=clock();
 try{
   log('Checking WebGPU and the Blood dispatch bridge');
   rec.rejectedFrames=await PT.test();
   check(navigator.gpu,'Use current Chrome on localhost');
   const adapter=await navigator.gpu.requestAdapter({powerPreference:'high-performance'});
   check(adapter,'WebGPU adapter unavailable');
   const info=adapter.info||{},name=[info.vendor,info.architecture,info.description].filter(Boolean).join(' ')||'Unknown';
   rec.adapter={name,software:!!(info.isFallbackAdapter||adapter.isFallbackAdapter||/software|swiftshader|llvmpipe|warp\b/i.test(name))};
   el('gpu').textContent=name;
   dev=await adapter.requestDevice();
   dev.addEventListener('uncapturederror',e=>problem=e.error.message);
   dev.lost.then(v=>{if(v.reason!=='destroyed')problem='Lost device '+v.message});
   dev.pushErrorScope('validation');
   const verify=async()=>{const e=await dev.popErrorScope();if(e||problem)throw Error(e?.message||problem);dev.pushErrorScope('validation')};
   const wasm=await (await fetch('/bridge.wasm')).arrayBuffer();
   const {instance:{exports:api}}=await WebAssembly.instantiate(wasm,{env:{
     wgpuComputePassEncoderDispatchWorkgroups(token,x,y,z){
       check(token===1n&&g.pass,'inactive pass');g.pass.dispatchWorkgroups(x,y,z)
     }
   }});
   api.__wasm_call_ctors?.();
   g=new Adapter(dev,api);await g.init(manifest.shaders);await verify();
   rec.init_s=(clock()-start)/1000;
   log('Native Blood · loading G025');
   let raw=await post('start/'+mode+'/'+policy);
   for(;;){
     const [m,a]=packet(raw);
     if(m.op==='error')throw Error(m.message);
     if(m.op==='done'){
       rec.audit=m.audit;rec.setup=m.setup;rec.status=m.audit.status;
       rec.elapsed_s=(clock()-start)/1000;
       session=null;
       finish();break;
     }
     session=m.session;
     let body,stats={};
     const t=clock();
     if(m.op==='mesh'){
       log('Uploading the mesh and '+m.sizes.length+' pressure levels');
       a.nv=m.nv;
       lane=new Lane(g,hierarchy(g,a,m.sizes),a);
       await g.q.onSubmittedWorkDone();
       rec.staticBytes=raw.byteLength;rec.levels=m.sizes;
       rec.allocatedBytes=g.pool.reduce((s,b)=>s+b.size,0);
     }else if(m.op==='pressure'){
       const {field,...other}=await lane.pressure(m,a);
       body=field;stats=other;
     }else if(['gp','gu'].includes(m.op)){
       body=(await lane[m.op]([a.x])).value;
     }else if(m.op==='row'){
       const r=m.row;
       rec.rows.push(r);el('progress').value=rec.rows.length;
       log((r.kind==='blood'?'Blood CPU':'Blood + WebGPU')+' · step '+r.step+' / 320 · '+r.pressure.cycles+
         ' cycles · '+r.wall.toFixed(3)+' s · '+(r.pressure.converged?'pressure OK':'pressure HOLD'));
       plot();
     }else throw Error('Invalid command');
     if(m.op!=='row'){await verify();stats.device_ms=clock()-t}
     raw=await post('reply/'+session+'/'+m.seq,body,stats);
   }
 }catch(e){
   if(session)post('stop/'+session+'/0').catch(()=>{});
   rec.status='HOLD';rec.reason=e.message;log('HOLD · '+e.message);console.error(e.stack);
 }finally{
   g?.clear();dev?.destroy();
   for(const key of ['quick','full','adaptive','save'])el(key).disabled=false;
 }
}
document.addEventListener('visibilitychange',()=>{if(document.hidden&&report?.status==='RUNNING')report.hidden=true});
el('save').onclick=()=>{
 const a=document.createElement('a');
 a.href=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:'application/json'}));
 a.download='Osprey-M527-'+report.mode+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000);
};
fetch('/manifest').then(r=>r.json()).then(m=>{
 manifest=m;
 el('gpu').textContent=m.machine['machdep.cpu.brand_string']||m.machine.arch;
 for(const mode of ['quick','full']){
   el(mode).disabled=false;el(mode).onclick=()=>run(mode);
 }
 plot();
}).catch(e=>log(e.message));
