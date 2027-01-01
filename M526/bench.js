'use strict';
const el=id=>document.getElementById(id);
const read=async(path,bin=true)=>{
 const response=await fetch('/'+path);check(response.ok,path);
 return bin?response.arrayBuffer():response.json();
};
let manifest,result;
const log=msg=>{console.log(msg);el('status').textContent=msg};
const label=i=>i?'Motor off':'Powered';
const fmt=x=>x.toFixed(2);
const median=a=>[...a].sort((x,y)=>x-y)[a.length>>1];
async function run(full){
 const start=clock(),{machine,meta,native,shaders}=manifest;
 const n=meta.levels[0],reps=full?5:1;
 const R=result={version:'Osprey M5.26',status:'RUNNING',hardware:'UNTESTED',machine,native,full,reps,
   hidden:document.hidden,utc:new Date().toISOString(),browser:navigator.userAgent,fixture:meta.sha256,
   levels:meta.levels,references:meta.cases,tolerance:meta.tolerance,cap:meta.cap,checks:{},rows:[]};
 for(const k of ['save','quick','full'])el(k).disabled=true;
 el('rows').replaceChildren();trend([]);
 for(const id of ['gain0','gain1','pair','worst'])el(id).textContent='—';
 el('verdict').textContent='Solving from zero pressure with a fresh RHS upload.';el('progress').value=0;
 let g,dev,problem;
 try{
   R.checks.rejected=await PT.test();
   log('Checking adapter and pressure data');
   check(navigator.gpu,'Use a WebGPU browser on localhost');
   const adapter=await navigator.gpu.requestAdapter({powerPreference:'high-performance'});
   check(adapter,'WebGPU adapter unavailable');
   const info=adapter.info||{},name=[info.vendor,info.architecture,info.description].filter(Boolean).join(' ')||'Unknown';
   const software=!!(info.isFallbackAdapter||adapter.isFallbackAdapter||/software|swiftshader|llvmpipe|warp\b/i.test(name));
   R.adapter={name,software};el('gpu').textContent=name;
   dev=await adapter.requestDevice();
   dev.addEventListener('uncapturederror',e=>problem=e.error.message);
   dev.lost.then(v=>{if(v.reason!=='destroyed')problem='Lost device '+v.message});
   dev.pushErrorScope('validation');
   const verify=async()=>{const e=await dev.popErrorScope();if(e||problem)throw Error(e?.message||problem);dev.pushErrorScope('validation')};
   const [raw,wasm,host]=await Promise.all([read('pressure.bin'),read('bridge.wasm'),native?read('native'):null]);
   const sha=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',raw)),v=>v.toString(16).padStart(2,'0')).join('');
   check(sha===meta.sha256,'pressure data checksum');
   const data={};
   for(const [key,[offset,len,type]] of Object.entries(meta.arrays))data[key]=new (type==='f'?F:U)(raw,offset,len);
   const {instance:{exports:api}}=await WebAssembly.instantiate(wasm,{env:{
     wgpuComputePassEncoderDispatchWorkgroups(token,x,y,z){
       check(token===1n&&g.pass,'inactive pass');g.pass.dispatchWorkgroups(x,y,z)
     }
   }});
   api.__wasm_call_ctors?.();
   g=new Adapter(dev,api);
   await g.init(shaders);
   const inputs=meta.cases.map(({name},i)=>{
     const b=data[name+'B'],foam=data[name+'P'],cpu=native?new F(host,i*4*n,n):null;
     const ref=residual(data,foam,b);
     check(Math.abs(ref-meta.cases[i].foamOnBloodL2)<1e-5,'reference mismatch');
     if(cpu){
       const e=residual(data,cpu,b);
       native[i].trueResidual=e;native[i].vsFoam=relative(cpu,foam);
       check(e<=meta.tolerance&&native[i].vsFoam<.01,'native reference mismatch');
     }
     return {b,b2:norm2(b),foam,cpu};
   });
   R.checks.rhsDifference=relative(inputs[1].b,inputs[0].b);
   check(R.checks.rhsDifference>0,'duplicate inputs');
   const prep=clock();
   const H=hierarchy(g,data,meta.levels),lanes=[new Lane(g,H,meta),new Lane(g,H,meta)];
   await g.q.onSubmittedWorkDone();await verify();
   R.prepare_ms=clock()-prep;
   R.allocatedBytes=g.pool.reduce((v,b)=>v+b.size,0);
   log('Checking PT01 dense, sparse and resident paths');
   const lane=lanes[0],b=inputs[0].b.slice(),paths=[];
   for(const [change,mode] of [[0,'full'],[.01,'patch'],[.08,'patch'],[.5,'full'],[0,'resident']]){
     const ids=U.from({length:Math.floor(change*n)},(_,i)=>i);
     for(const j of ids)b[j]+=1;
     const tx=await lane.sync(b,change===.08?ids:null);
     check(tx.kind===mode,'transport mismatch');
     const v=(await lane.readRhs()).value,bits=new U(b.buffer);
     check(new U(v.buffer).every((value,i)=>value===bits[i]),'mirror mismatch');
     paths.push(tx);
   }
   R.checks.transfers=paths;await verify();
   R.setup_ms=clock()-start;
   let completed=0;
   const total=full?17:3;
   async function trial(which,warm=false){
     const message=which.length===2?'Concurrent pair':label(which[0]);
     const progress=which.map(()=>0);
     // Include a fresh host RHS upload and the final solution copy in every solve.
     for(const i of which)lanes[i].valid=false;
     const started=clock();
     const outputs=await Promise.all(which.map((i,j)=>lanes[i].solve(inputs[i],(step,err)=>{
       progress[j]=step;
       log((warm?'Warmup':(completed+1)+' / '+total)+' · '+message+' · cycles '+progress.join(' / ')+' · residual '+err.toExponential(2))
     })));
     const elapsed=clock()-started;
     await verify();
     const row={which,warm,elapsed_ms:elapsed,solves:[]};
     R.rows.push(row);
     for(const [j,{field,...run}] of outputs.entries()){
       const i=which[j],{b,foam,cpu}=inputs[i];
       const e=residual(data,field,b),vsFoam=relative(field,foam),vsNative=cpu?relative(field,cpu):null;
       row.solves.push({...run,e,vsFoam,vsNative});
       check(e<=meta.tolerance&&vsFoam<.01&&(!cpu||vsNative<.001),'field gate '+JSON.stringify({e,vsFoam,vsNative}));
     }
     el('progress').value=++completed/total;
     if(which.length===1)trend(R.rows);
     const tr=el('rows').insertRow(0);
     for(const value of [(warm?'Warmup · ':'')+message,fmt(elapsed),...['iterations','e','vsNative','vsFoam'].map(k=>row.solves.map(v=>v[k]===null?'—':k==='iterations'?v[k]:v[k].toExponential(2)).join(' / '))])tr.insertCell().textContent=value;
     return row;
   }
   if(full){await trial([0],true);await trial([1],true)}
   for(let j=0;j<reps;j++){
      const order=[[0],[1],[0,1]];
      for(let k=0;k<3;k++)await trial(order[(j+k)%3]);
   }
   const ms=[[0],[1],[0,1]].map(w=>median(R.rows.filter(r=>!r.warm&&String(r.which)===String(w)).map(r=>r.elapsed_ms)));
   R.summary={median_ms:ms,throughput:(ms[0]+ms[1])/ms[2],speedups:native?native.map((v,i)=>v.median_ms/ms[i]):null};
   R.status='PASS';R.elapsed_s=(clock()-start)/1000;
   if(full&&!software&&!R.hidden&&native&&name!=='Unknown')R.hardware=R.summary.speedups.every(x=>x>=2)?'PASS':'HOLD';
   display(R);
   log('Numerical PASS · 2× target '+R.hardware+' · '+fmt(R.elapsed_s)+' s');
 }catch(e){R.status='HOLD';R.reason=String(e);log('HOLD · '+e.message);console.error(e.stack)}
 finally{dev?.destroy();for(const k of ['save','quick','full'])el(k).disabled=false}
}
document.addEventListener('visibilitychange',()=>{if(result&&result.status==='RUNNING'&&document.hidden)result.hidden=true});
el('save').onclick=()=>{
 const url=URL.createObjectURL(new Blob([JSON.stringify(result,null,2)],{type:'application/json'}));
 const a=document.createElement('a');a.download='Osprey-M526-'+(result.full?'full':'quick')+'.json';a.href=url;a.click();
 setTimeout(()=>URL.revokeObjectURL(url),3000);
};
read('manifest',false).then(m=>{
 manifest=m;trend([]);
 el('cpu').textContent=m.machine['machdep.cpu.brand_string']||m.machine.arch;
 el('native').textContent=m.native?'Native Blood median · '+m.native.map((r,i)=>label(i)+' '+fmt(r.median_ms)+' ms ('+r.cycles+' cycles)').join(' · '):'Browser-only mode';
 for(const k of ['quick','full']){el(k).disabled=false;el(k).onclick=()=>run(k==='full')}
 log('Ready · '+(m.native?'Native Blood verified':'Web only'));
}).catch(e=>log(e.message));

function trend(rows){
 const lines=[0,1].map(i=>rows.filter(r=>r.which.length===1&&r.which[0]===i).at(-1)?.solves[0]?.trace||[]);
 const max=Math.max(24,...lines.flat().map(p=>p[0]));
 const x=i=>60+806*i/max,y=e=>16-30*Math.log10(Math.max(1e-5,Math.min(1,e)));
 let s='';
 for(let i=0;i<=5;i++){
   const h=y(10**-i);
   s+='<path d="M60 '+h+' H866" stroke="'+(i===4?'#b0bccb':'#2b4254')+'" '+(i===4?'stroke-dasharray="6,6"':'')+'/><text x="7" y="'+(h+4)+'" fill="#afc6d7" font-size="13">1e−'+i+'</text>';
 }
 for(let i=0;i<=max;i+=Math.ceil(max/6))s+='<text x="'+x(i)+'" y="189" fill="#afc6d7" text-anchor="middle" font-size="13">'+i+'</text>';
 lines.forEach((line,i)=>{
  if(!line.length)return;
  const color=i?'#ffc484':'#75dfc8';
  s+='<polyline fill="none" stroke="'+color+'" stroke-width="2" '+(i?'stroke-dasharray="5,5"':'')+' points="'+[[0,1],...line].map(([k,e])=>x(k)+','+y(e)).join(' ')+'"/>';
  for(const [k,e] of line){
   const shape=i?'<path d="M0 -6L6 0L0 6L-6 0Z" fill="none" stroke="'+color+'"/>':'<circle r="3" fill="'+color+'"/>';
   s+='<g transform="translate('+x(k)+' '+y(e)+')"><title>'+label(i)+' · '+k+' cycles · '+e.toExponential(4)+'</title>'+shape+'</g>';
  }
 });
 el('trend').innerHTML=s;
}
function display(R){
 const {speedups,throughput,median_ms}=R.summary;
 const ratio=v=>v?fmt(v)+'×':'—';
 el('gain0').textContent=ratio(speedups?.[0]);
 el('gain1').textContent=ratio(speedups?.[1]);
 el('pair').textContent=ratio(throughput);
 el('worst').textContent=Math.max(...R.rows.flatMap(r=>r.solves.map(v=>v.e))).toExponential(2);
 const reason=R.adapter.software?'Software adapter. Timing is diagnostic only.':!R.native?'Native control unavailable.':!R.full?'Quick run. Use Full to test the speed target.':R.hidden?'Background tab detected. Repeat in the foreground.':R.hardware==='UNTESTED'?'Unidentified GPU.':'2× target · '+R.hardware;
 el('verdict').textContent='GPU medians · '+median_ms.map(fmt).join(' / ')+' ms (powered, motor off, pair). '+reason;
}
