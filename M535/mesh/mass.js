// Preliminary engineering inventory, mm / g. Compute line and shell strip centroids.
// The geometric core handles untwisted structural stock independently of skin shear.
function weigh(model){
 const {parts,p}=model, items=[], table={};
 function add(cat,name,g,c,size=[0,0,0]){
   items.push({cat,name,g,c,size});table[cat]=(table[cat]||0)+g;
 }
 function mean(a,b,w=.5){return a.map((x,i)=>x*(1-w)+b[i]*w)}
 function ring(s,d){
   let A=0,L=0,c=[0,0,0],n=s.length,j=d===0?1:0;
   const start=s[0];let lo=Math.min(...s.map(p=>p[j])),hi=Math.max(...s.map(p=>p[j]));
   for(let i=0;i<n;i++){
    let a=s[i],b=s[(i+1)%n],v=(a[j]-start[j])*(b[2]-start[2])-(a[2]-start[2])*(b[j]-start[j]);
    L+=Math.hypot(a[j]-b[j],a[2]-b[2]);A+=v;
    for(let k=0;k<3;k++) c[k]+=v*(start[k]+a[k]+b[k])/3;
   }
   return {A:Math.abs(A)/2,L,c:c.map(x=>x/A),ch:hi-lo}
 }
 const payload=[p.battery,62,80,12,90,32,p.fpga];let idx=0;
 for(let q of parts){
   if(q.group==='payload')add('Avionics & batteries',q.name,payload[idx++],q.c,q.size);
   if(['boom','arm','spar'].includes(q.group)&&q.type==='tube'){
    let size=q.a.map((x,k)=>Math.abs(x-q.b[k])),len=Math.hypot(...size);
    add('Carbon stock',q.name,1.55e-3*len*Math.PI*(q.r*q.r-q.ri*q.ri),mean(q.a,q.b),size);
   }
   if(q.type==='loft'&&['fins','collar','duct'].includes(q.group)){
     // A passage liner has two perimeters. Vanes, collars and fairings
     // receive the same skin model with a low-density enclosed core.
     if(q.group==='duct'&&q.open&&!(q.name==='Nose_Plenum'||q.name.endsWith('Bypass')))continue;
     const liner=q.group==='duct'&&q.open;
     const rows=q.sections;
     const centroid=r=>[0,1,2].map(k=>r.reduce((v,p)=>v+p[k],0)/r.length);
     const perimeter=r=>r.reduce((v,p,i)=>v+Math.hypot(...p.map((x,j)=>x-r[(i+1)%r.length][j])),0);
     function area(r){
       const a=q.group==='fins'?0:1,b=a+1;
       return Math.abs(r.reduce((sum,t,i)=>{let u=r[(i+1)%r.length];return sum+t[a]*u[b]-t[b]*u[a]},0))/2
     }
     for(let j=1;j<rows.length;j++){
       const r=rows[j-1],t=rows[j],a=centroid(r),b=centroid(t),d=Math.hypot(...a.map((v,i)=>v-b[i]));
       const wet=d*(perimeter(t)+perimeter(r))*.5,vol=(area(t)+area(r))*.5*d;
       const skin=wet*p.skin*(liner?2:1);
       const stock=liner?skin:Math.min(skin,vol)+Math.max(0,vol-skin)*p.infill;
       add('Printed shells',q.name,p.foam*.001*stock,mean(a,b));
     }
     continue;
   }
   if(q.type==='loft'&&q.family==='vertical')continue;
   if(q.type==='loft'){
    let hull=q.group==='hull',d=hull?0:1,prev;
    for(let s of q.sections){
     let t=ring(s,d);
     if(prev){
       let width=Math.abs(t.c[d]-prev.c[d]),c=mean(t.c,prev.c);
       // Omit wing material occupied by the central pod.
       if(!hull)width=Math.min(width,Math.max(0,Math.max(Math.abs(t.c[1]),Math.abs(prev.c[1]))-92*p.width));
       let wet=width*(prev.L+t.L)/2,vol=hull?wet*3:width*(prev.A+t.A)/2,
        skin=wet*p.skin*(hull?2:1),gram=p.foam/1000*(skin+p.infill*Math.max(0,vol-skin));
       if(width>0)add('Printed shells',q.name,gram,c,hull?[width,0,0]:[(t.ch+prev.ch)/2,width,0]);
     }prev=t;
    }
   }
 }
 for(const q of parts)if(q.name.endsWith('_Boom_Fairing')){
  // Thin four-sided skin outside the boom. Preserve the original reference.
  const [x,y,z]=q.size;
  add('Printed shells',q.name,2*(y+z)*x*p.skin*p.foam*.001,q.c,q.size);
 }
 for(let s of [-1,1]){
  add('Propulsion','Front drive',212+1.8*(p.prop-10),[p.pivotX-38*Math.cos(p.tilt*Math.PI/180),s*p.station,p.pivotZ+38*Math.sin(p.tilt*Math.PI/180)]);
  add('Mounts & hardware','Actuators',17,[174,.35*s*p.span,p.wingZ]);
  add('Mounts & hardware','Clamps and saddles',43+(p.arch==='C'?22:0),[125,s*p.boom,-68]);
  if(p.finShape==='ellipse'||p.finShape==='semi'){
   // The equal-area fins keep the existing printed stock allowance.
   // Distribute it in strips on the projected panel and moving surface.
   const grams=28*p.fin/150*(110+p.rudder)/141,area=p.fin*(110+.86*p.rudder);
   for(const part of parts.filter(q=>q.family==='vertical'&&Math.sign(q.c[1])===s)){
     let prev=null;
     for(const r of part.sections){
       const lo=Math.min(...r.map(t=>t[0])),hi=Math.max(...r.map(t=>t[0])),z=r[0][2],x=(hi+lo)*.5,w=hi-lo;
       if(prev){
         const h=z-prev.z,A=h*.5*(w+prev.w),mu=(prev.w+2*w)/(3*(prev.w+w));
         add('Printed shells',part.name,grams*A/area,[prev.x+mu*(x-prev.x),p.boom*s,prev.z+mu*h],[(prev.w+w)*.5,part.size[1],h]);
       }
       prev={x,z,w};
     }
   }
  }else add('Printed shells','Fin and rudder',28*p.fin/150*(110+p.rudder)/141,[p.tailX+22,p.boom*s,p.fin/2-78],[110+p.rudder,9,p.fin]);
  add('Mounts & hardware','Skids',30,[0,s*84,-242],[378,12,16]);
 }
 add('Printed shells','Stabilizer',79*p.boom/315*p.tailChord/100,[p.tailX+10,0,p.tailZ],[p.tailChord,p.boom*2,9]);
 add('Propulsion','Rear drive',130+1.8*((p.rearProp??p.prop)-10),[p.rearX,0,p.rearZ-25]);
 add('Avionics & batteries','GNSS',16,parts.find(q=>q.name==='GNSS_Compass')?.c||[p.tailX+13,-p.boom,p.fin-54]);
 const pivot=parts.find(q=>q.name==='Camera_Drum').a;
 add('Avionics & batteries','Camera and tilt',71,[pivot[0],0,pivot[2]+8]);
 add('Mounts & hardware','Trays and dock',161,[38,0,-104]);
 add('Mounts & hardware','Cabling',125+.065*(2*(p.station-475)+p.rearX-530+2*(p.tailX-787)),[90,0,-80]);
 add('Mounts & hardware','Miscellaneous provision',130,[90,0,-45]);
 const g=items.reduce((s,i)=>s+i.g,0), cg=[0,1,2].map(k=>items.reduce((s,i)=>s+i.g*i.c[k],0)/g);
 const inertia=cg.map((_,j)=>cg.map((_,k)=>items.reduce((sum,i)=>{
  let r=i.c.map((u,n)=>u-cg[n]);let a=j===k?r.reduce((v,x,h)=>v+(h===k?0:x*x+i.size[h]**2/12),0):-r[k]*r[j];
  return sum+a*i.g*1e-9;
 },0)));
 const S=p.span*p.chord*(1+p.taper)/2/1e6,mac=2*p.chord*(1+p.taper+p.taper*p.taper)/(3*(1+p.taper)),
 w=g*.00981, fRear=(cg[0]-p.pivotX)/(p.rearX-p.pivotX), arm=p.tailX-cg[0],pk=items.filter(a=>a.cat==='Avionics & batteries'&&a.name!=='GNSS'),
 total=pk.reduce((s,a)=>s+a.g,0),xc=pk.reduce((s,a)=>s+a.g*a.c[0],0)/total;
 return {g,cg,inertia,table,S,mac,loading:g*.001/S,vt:2*p.fin*(110+p.rudder)*arm/(S*1e6*p.span),vh:2*p.boom*p.tailChord*arm/(S*1e6*mac),
   hoverN:[w*(1-fRear)/2,w*fRear],pod:[xc,xc+(-114-p.packX)*(p.battery+80)/total,xc+(-82-p.packX)*(p.battery+80)/total]};
}
if(typeof module!=='undefined'&&module.exports)module.exports=weigh;
