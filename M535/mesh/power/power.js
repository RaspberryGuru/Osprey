// All quantities SI other than RPM, nominal propeller dimensions in inches, and motor KV.
// Fixed archived trim condition. The aerodynamic drag remains a user-specified
// input for off-design sensitivity checks. Two identical axial tractors.
const REF=Object.freeze({id:'g025x2945',speed:15,alpha:2,delta:1.816,watts:125.06245736641857,lift:40.08394153131486,weight:40.14820743651677});
const BASE=Object.freeze({speed:15,drag:REF.watts/15,extra:0,rho:1.204,kv:900,R:.09,i0:1,esc:97,volts:21.6,
   wh:216,accessible:90,reserve:20,ground:2,hotel:10,compute:30,minutes:57});
const Dmetres=p=>(p.diameterIn??p.diameter)*.0254;
const category=p=>p.source.startsWith('UIUC')?'UIUC':p.source;
const rpmLimit=p=>p.maxRPM??(p.id.startsWith('apce_')?150000/p.diameter:p.id.startsWith('apcsf_')?65000/p.diameter:p.id.startsWith('apcsp_')?190000/p.diameter:null);
function validateCase(c){
 for(let k in BASE)if(!Number.isFinite(c[k]))throw Error('Expected numeric '+k);
 if(['speed','rho','volts','kv','esc','wh','accessible','minutes','drag'].some(k=>c[k]<=0)||
 ['extra','i0','R','reserve','ground','hotel','compute'].some(k=>c[k]<0)||
 c.reserve>=100||c.esc>100||c.accessible>100||budget(c).energy<=0)throw Error('Invalid cruise inputs');
}
function budget(c){
 const T=(c.drag+c.extra)/2,energy=c.wh*c.accessible/100*(1-c.reserve/100)-c.ground,
 allowed=energy*60/c.minutes,propLimit=allowed-c.hotel-c.compute;
 return {T,energy,allowed,propLimit,useful:2*T*c.speed};
}
// Every coefficient lookup stays inside the common J support of two sweeps.
// Some UIUC files are partial runs at very close RPM. Do not extrapolate a partial run.
function coefficients(curve,j) {
 const a=curve.points;
 if(j<a[0][0]-1e-10||j>a.at(-1)[0]+1e-10)return null;
 let l=0,h=a.length-1;
 while(h>l+1){let i=(l+h)>>1;if(a[i][0]<=j)l=i;else h=i;}
 const f=Math.max(0,Math.min(1,(j-a[l][0])/(a[h][0]-a[l][0])));
 return [1,2].map(i=>a[l][i]*(1-f)+a[h][i]*f);
}
function pairAt(p,rpm,j){
 let low=[],high=[],lo=-Infinity,hi=Infinity;
 for(const t of p.curves){
  if(j<t.points[0][0]-1e-10||j>t.points.at(-1)[0]+1e-10)continue;
  if(t.rpm<=rpm&&t.rpm>=lo){if(t.rpm>lo)low=[];low.push(t);lo=t.rpm;}
  if(t.rpm>=rpm&&t.rpm<=hi){if(t.rpm<hi)high=[];high.push(t);hi=t.rpm;}
 }
 return low.length&&high.length?[low,high]:null;
}
function mapAt(p,c,rpm,pair=null){
 const n=rpm/60,d=Dmetres(p),j=c.speed/n/d;
 if(!pair)pair=pairAt(p,rpm,j);
 if(!pair)return null;
 const a=pair[0][0].rpm,b=pair[1][0].rpm;
 if(rpm<a-1e-7||rpm>b+1e-7)return null;
 const w=b===a?0:(rpm-a)/(b-a);
 let ct=0,cp=0;
 for(let k=0;k<2;k++)for(let sw of pair[k]){
   const v=coefficients(sw,j);if(!v)return null;
   const f=(k?w:1-w)/pair[k].length;ct+=v[0]*f;cp+=v[1]*f;
 }
 const thrust=ct*c.rho*n*n*d**4,power=cp*c.rho*n**3*d**5;
 return {rpm,j,ct,cp,thrust,power,torque:power/(2*Math.PI*n),rpmRange:[a,b],files:[...new Set(pair.flat().map(t=>t.file))]};
}
function crossing(fn,low,high,target) {
 let a=fn(low),b=fn(high);
 if(!a||!b||a.thrust>target+1e-9||b.thrust<target-1e-9)return null;
 for(let k=0;k<46;k++){
   const x=(low+high)/2,q=fn(x);
   if(!q)return null;
   if(Math.abs(q.thrust-target)<1e-10)return q;
   if(q.thrust<target)low=x;else high=x;
 }
 const v=fn((low+high)/2);
 return v&&Math.abs(v.thrust-target)<1e-7?v:null;
}
function lookup(p,c,target) {
 // Split the search at RPM and sweep-support boundaries. Never bisect a gap.
 const Jscale=c.speed*60/Dmetres(p);
 let cuts=new Set();
 for(let sw of p.curves){
   cuts.add(sw.rpm);
   for(let j of [sw.points[0][0],sw.points.at(-1)[0]])if(j>0)cuts.add(Jscale/j);
 }
 const pts=[...cuts].sort((x,y)=>x-y);
 const roots=[];
 for(let i=1;i<pts.length;i++){
   const lo=pts[i-1],hi=pts[i],mid=(lo+hi)/2,pair=pairAt(p,mid,Jscale/mid);
   if(!pair||hi-lo<1e-8)continue;
   const v=crossing(rpm=>mapAt(p,c,rpm,pair),lo,hi,target);
   if(v&&!roots.some(r=>Math.abs(r.rpm-v.rpm)<.1))roots.push(v);
 }
 if(roots.length>1)return {reason:'Ambiguous RPM brackets'};
 return roots[0]||{reason:'Outside sweep coverage'};
}
function analytical(p,c,target) {
 const d=Dmetres(p),start=Math.max(1200,60*c.speed/d*.32),cap=.65*343*60/(Math.PI*d);
 const solve=rpm=>({rpm,...bladeElement(p,rpm,c.speed,c.rho)});
 const v=crossing(solve,start,cap,target);
 if(v?.stall>6)return {reason:'Stall model on over 25% of blade'};
 if(!v||!v.converged||v.brake||v.tipMach>.65)return {reason:'No regular BEMT root below Mach 0.65'};
 const n=v.rpm/60;
 return {rpm:v.rpm,j:c.speed/(n*d),ct:v.thrust/(c.rho*n*n*d**4),cp:v.power/(c.rho*n**3*d**5),
   thrust:v.thrust,power:v.power,torque:v.torque,files:[]};
}
function evaluate(p,c=BASE) {
 validateCase(c);
 const {T,energy,allowed,useful}=budget(c);
 const v=category(p)==='Analytical'?analytical(p,c,T):lookup(p,c,T);
 if(v.reason)return {p,ok:false,...v};
 const R=Dmetres(p)/2,n=v.rpm/60,omega=2*Math.PI*n;
 const vi=(Math.sqrt(c.speed**2+2*T/(Math.PI*R*R*c.rho))-c.speed)/2;
 const eta=T*c.speed/v.power,etaIdeal=c.speed/(c.speed+vi);
 const kt=60/(2*Math.PI*c.kv),current=v.torque/kt+c.i0,emf=v.rpm/c.kv,
   voltage=emf+current*c.R,duty=voltage/c.volts,motorIn=current*voltage,
   pairPower=2*motorIn/(c.esc/100),total=pairPower+c.compute+c.hotel;
 const maxRPM=rpmLimit(p),tipMach=Math.hypot(c.speed,omega*R)/343;
 const reason=!(v.power>0&&eta<=etaIdeal+1e-6)?'Fails ideal disk bound':
   (maxRPM&&v.rpm>maxRPM)?'Above APC RPM limit':tipMach>.65?'Tip Mach above 0.65':duty>1?'Insufficient bus voltage':'';
 return {p,...v,ok:!reason,reason,eta,etaIdeal,vi,kt,current,voltage,duty,pairPower,total,
   motorIn,ohmic:2*current**2*c.R,noLoad:2*emf*c.i0,escLoss:pairPower-2*motorIn,
   busA:total/c.volts,minutes:60*energy/total,remaining:energy-total*c.minutes/60,
   computeCeiling:allowed-pairPower-c.hotel,chain:useful/pairPower,tipMach,maxRPM};
}
function geometryFor(p,db){
 if(p.geometry?.length)return {p,label:p.geometryFile||'Generic planform'};
 const alt=db.find(x=>x.source==='APC'&&x.pitch===p.pitch&&x.diameter===p.diameter&&x.blades===p.blades&&x.id.endsWith('E'));
 return {p:{...p,geometry:alt?.geometry??syntheticProp(p.diameter,p.pitch,p.blades).geometry},label:alt?'Proxy · '+alt.geometryFile:'Proxy · generic planform'};
}
function annuli(v,c,db) {
 if(!v.ok)throw Error('Choose a supported operating point.');
 const g=geometryFor(v.p,db),b=bladeElement(g.p,v.rpm,c.speed,c.rho);
 const warnings=b.warnings.slice();
 if(g.label.startsWith('Proxy'))warnings.push('Blade stations use a geometry proxy.');
 const ratioT=b.thrust/v.thrust,ratioQ=b.torque/v.torque;
 if(Math.max(Math.abs(1-ratioT),Math.abs(1-ratioQ))>.25)warnings.push('Raw blade loads differ from the map by over 25%.');
 const valid=b.converged&&b.thrust>0&&b.torque>0&&b.brake===0;
 // Only signed, regular BEMT profiles are eligible. Preserve both total loads.
 let fluidPower=0,regular=valid;
 const rings=valid?b.rings.map(row=>{
   let {r,r0,r1}=row;
   let dT=row.dT/ratioT,dQ=row.dQ/ratioQ,area=Math.PI*(r1*r1-r0*r0),load=dT/area;
   const disc=c.speed*c.speed+2*load/c.rho;
   if(disc<0)regular=false;
   const vi=(Math.sqrt(Math.max(0,disc))-c.speed)/2,vt=dQ/(2*c.rho*area*(c.speed+vi)*r);
   fluidPower+=dT*(c.speed+vi)+dQ*vt/r;
   return {...row,dT,dQ,vi,vt,area,load};
 }):[];
 if(b.stall>6)warnings.push('Stall model on over 25% of blade. Source export held.');
 if(!regular)warnings.push('No physical annular induction solution. Source export held.');
 if(fluidPower>v.power+1e-6)warnings.push('Estimated fluid work exceeds shaft power. Source export held.');
 return {rings,geometry:g.label,ratioT,ratioQ,warnings,fluidPower,exportable:regular&&b.stall<=6&&fluidPower<=v.power+1e-6};
}
// Optimistic necessary condition. Give the entire airborne allocation to cruise.
// Search a discrete grid directly so that a map-coverage gap stays a gap.
function dragScreen(p,c) {
 if(category(p)==='Analytical')return null;
 const b=budget(c);
 for(let i=Math.min(160,Math.floor((b.propLimit/c.speed-c.extra)*10+1e-8));i>=10;i--){
   const w=evaluate(p,{...c,drag:i/10});
   if(w.ok&&w.total<=b.allowed+1e-8)return {drag:i/10,total:w.total,change:1-i/10/c.drag};
 }
 return null;
}
function diskCase(v,c,db,airframe=null) {
 const a=annuli(v,c,db);
 if(!a.exportable)throw Error(a.warnings.join(' '));
 const {p,...result}=v;
 const {rings,...diagnostics}=a;
 const disks=[1,-1].map(spin=>({id:spin===1?'port':'starboard',center:[-.246,-spin*.352,(airframe?.pivotZ??-78)*.001],spin,
   thrust:v.thrust,torque:v.torque,rings}));
 return {version:'M5.18.2',condition:'Prescribed twin cruise disks · still air, +X downstream · SI except rpm, degrees and prop inches',
  limitations:'Unpowered G025 reference drag. Isolated prop maps. No installed trim, VTOL, controller or safety claim.',
  base:REF.id,reference:REF,airframe,inputs:c,budget:budget(c),rho:c.rho,propeller:{id:p.id,name:p.name,
  source:p.source,diameter:p.diameter,diameterIn:p.diameterIn??p.diameter,pitch:p.pitch,blades:p.blades,camberPct:p.camberPct,
  stations:geometryFor(p,db).p.geometry},result,diagnostics,disks};
}
