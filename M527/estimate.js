'use strict';
const el=id=>document.getElementById(id);
function plot(){
 const start=el('late').checked?241:1;
 const series=manifest.foam.slice(start-1).map((loads,i)=>({step:start+i,loads}));
 const rows=(report?.rows||[]).filter(r=>r.step>=start);
 let svg='';
 for(const [j,name] of ['Lift · N','Drag · N','Pitch · N·m'].entries()){
   const values=series.concat(rows).map(r=>r.loads[j]);
   const min=Math.min(...values),max=Math.max(...values);
   const x=i=>73+512*(i-start)/(320-start),y=v=>116+120*j-86*(v-min)/(max-min||1);
   svg+='<g fill="#aac2d2" font-size="12"><text x="3" y="'+(16+120*j)+'">'+name+'</text>';
   for(const v of [min,(min+max)/2,max]){
     svg+='<path stroke="#243d4f" d="M73 '+y(v)+'H585"/><text text-anchor="end" x="66" y="'+(4+y(v))+'">'+v.toFixed(start>1?4:2)+'</text>';
   }
   for(const [line,color] of [[series,'#8198b3'],[rows.filter(r=>r.kind==='blood'),'#ffbc70'],[rows.filter(r=>r.kind==='hybrid'),'#60ebcb']]){
     if(!line.length)continue;
     const d=line.map(({step,loads},k)=>(line[k-1]?.step===step-1?'L':'M')+x(step)+' '+y(loads[j])).join('');
     svg+='<path fill="none" stroke="'+color+'" stroke-width="1.8" d="'+d+'"/>';
     if(line.length<=8)for(const r of line)svg+='<circle cx="'+x(r.step)+'" cy="'+y(r.loads[j])+'" fill="'+color+'" r="3"><title>Step '+r.step+' · '+r.loads[j].toFixed(5)+'</title></circle>';
   }
   svg+='</g>';
 }
 for(const step of [start,(start===1?80:260),(start===1?160:280),(start===1?240:300),320])
   svg+='<text fill="#aac2d2" font-size="12" text-anchor="middle" x="'+(73+512*(step-start)/(320-start))+'" y="372">'+step+'</text>';
 el('plot').innerHTML=svg;
}
el('late').onchange=plot;

const sum=a=>a.reduce((s,v)=>s+v,0),mean=a=>sum(a)/a.length;
function condition(rows,setup,cycles){
 // Time the cold step once. Weight the remaining two regimes by the
 // archived native PCG cycle counts, not by the number of sampled rows.
 const first=setup+rows[0].wall;
 if(rows.length===320)return {seconds:setup+sum(rows.map(r=>r.wall)),measured:true};
 check(rows.length===8,'Need 8 samples');
 const cost=r=>r.wall-sum(['gp','gu'].map(k=>r.profile[k]?.audit_s||0));
 const early=rows.slice(1,4),late=rows.slice(4);
 const avg=group=>mean(group.map(r=>cycles[r.step-1]));
 const weight=Math.max(0,Math.min(1,(mean(cycles.slice(1))-avg(late))/(avg(early)-avg(late))));
 const estimate=reduce=>first+319*(weight*reduce(early.map(cost))+(1-weight)*reduce(late.map(cost)));
 return {seconds:estimate(mean),measured:false,earlyWeight:weight,
   fast:estimate(v=>Math.min(...v)),slow:estimate(v=>Math.max(...v))};
}
function project(input,model){
 const {count,trim,eligible,probes,failed,other,fixed,hours}=input;
 const conditions=count*(trim+eligible/100*probes)+failed;
 const extra=count*other+fixed;
 const wall=s=>(conditions*s*input.cells/450532+extra)*(1+input.margin/100);
 const seconds=wall(model.seconds);
 return {conditions,extra,seconds,low:model.measured?null:wall(model.fast),
   high:model.measured?null:wall(model.slow),perNight:hours*3600/seconds};
}
function update(){
 if(!report?.models)return;
 const form=el('params');
 if(!form.checkValidity()||[...form.elements].some(x=>!x.value)){
   el('plan').textContent='Enter a valid value for each input.';delete report.projection;return;
 }
 const input=Object.fromEntries([...form.elements].map(x=>[x.id,+x.value]));
 const {hybrid,blood}=report.models;
 const h=project(input,hybrid),b=project(input,blood);
 report.projection={input,hybrid:h,blood:b};
 const hour=s=>(s/3600).toFixed(2)+' h',min=s=>(s/60).toFixed(2)+' min';
 el('plan').textContent=[
   ...(report.adapter.software||report.hidden||report.status==='HOLD'?['Diagnostic timing only · '+(report.adapter.software?'software adapter':report.hidden?'tab hidden':'HOLD')]:[]),
   h.conditions.toFixed(1)+' conditions · '+(h.extra?'with allowances':'solver only'),
   'Hybrid   '+hour(h.seconds)+' / gen',
   ...(h.low===null?[]:['Sample range   '+hour(h.low)+' – '+hour(h.high)]),
   'Blood CPU   '+hour(b.seconds)+' / gen',
   'Hybrid   '+h.perNight.toFixed(2)+' gen in '+input.hours+' h',
   'Blood CPU   '+b.perNight.toFixed(2)+' gen in '+input.hours+' h',
   'G025 hybrid   '+min(hybrid.seconds)+(hybrid.measured?' measured':' estimated'),
   'G025 CPU   '+min(blood.seconds)+' estimated'
 ].join('\n');
}
function stages(rec){
 const median=xs=>{
   const s=xs.slice().sort((a,b)=>a-b),i=s.length>>1;
   return s.length%2?s[i]:(s[i-1]+s[i])/2;
 };
 if(!rec.rows.every(x=>x.stages_s))return;
 const keys={assembly:'Momentum + assembly',pressure:'Pressure',flux:'Flux',grad_p:'Pressure gradient',
   velocity:'Velocity',grad_U:'Velocity gradient',turbulence:'SST',loads:'Loads'};
 const labels=['blood','hybrid'];
 const rows=labels.map(key=>rec.rows.filter(x=>x.kind===key&&x.step>1));
 const stat=Object.keys(keys).map(k=>rows.map(rs=>median(rs.map(r=>r.stages_s[k]))*1000));
 const max=Math.max(...stat.flat());
 let bars='<b>Stage</b><b>Blood CPU</b><b>Hybrid</b>';
 Object.values(keys).forEach((label,i)=>{
   bars+='<span>'+label+'</span>';
   stat[i].forEach((v,j)=>{
     const pct=100*v/max,color=j?'#17544e':'#604633';
     bars+='<span style="background:linear-gradient(to right,'+color+' '+pct+'%,#182c3b '+pct+'%)">'+v.toFixed(2)+'</span>';
   });
 });
 el('bars').innerHTML=bars;
 const mb=rows[1].map(r=>sum([...r.pressure.trials,r.profile.gp,r.profile.gu].map(t=>(t.upload||0)+(t.download||0)))/1e6);
 el('volume').textContent='Hybrid · median '+median(mb).toFixed(1)+' MB exchanged per step over loopback · '+(rec.allocatedBytes/1048576).toFixed(1)+' MiB in tracked WebGPU buffers';
 el('costs').hidden=false;
}
function finish(){
 const r=report,group=k=>r.rows.filter(x=>x.kind===k),a=r.audit;
 r.models=Object.fromEntries(['blood','hybrid'].map(k=>[k,condition(group(k),r.setup[k],manifest.cycles)]));
 const hh=group('hybrid'),time=sum(hh.map(x=>x.wall));
 const p=sum(hh.map(x=>x.seconds[1]-(x.profile.upload_static_s||0)));
 const gradients=['gp','gu'].map(k=>hh.filter(x=>x.profile[k].route==='gpu').length);
 const issues=a.missed.length;
 log(a.status+' · '+(hh.length-issues)+' / '+hh.length+' pressure checks passed · '+r.elapsed_s.toFixed(1)+' s session');
 el('results').textContent=[
   a.delta?'Steps 241–320 · ΔL, ΔD, ΔMy, ΔCm vs OpenFOAM\n'+a.delta.map(x=>x.toExponential(3)).join('  /  '):
    'Sample only · the late steps restart from a Blood checkpoint.',
   'Pressure incl. refresh and transfers, excl. static upload   '+(100*p/time).toFixed(1)+'% of sampled hybrid time',
   'GPU gradients · p '+gradients[0]+'/'+hh.length+'   U '+gradients[1]+'/'+hh.length,
   'Peak audited gradient error   '+a.gradient_max?.toExponential(2)+' relative L2'
 ].join('\n');
 stages(r);update();
}
el('params').oninput=update;
el('params').onsubmit=e=>e.preventDefault();

// Distinct condition files. cruise.json.gz duplicates the last centre.
const mixes={base:[2,100,450532],five:[27/12,100,499595],four:[64/18,1300/18,589337]};
for(const button of document.querySelectorAll('[data-mix]')){
 button.onclick=()=>{
   const [trim,eligible,cells]=mixes[button.dataset.mix];
   el('trim').value=trim.toFixed(4);el('eligible').value=eligible.toFixed(4);
   el('cells').value=cells;el('probes').value=4;update();
 };
}
