// Osprey M5.15 · all lengths mm in the A07 CAD frame. +x aft, +y starboard, +z up.
const PI=Math.PI, rad=PI/180, clamp=(x,a,b)=>Math.min(b,Math.max(a,x)),
 smooth=t=>(t=clamp(t,0,1),t*t*(3-2*t)), bump=t=>Math.max(0,1-t*t)**3;
const G4=[.4220185,.8969853,.497546,-.9232956,.3996328,.9113021],
 G6=[.4220185,.8969853,.430683,-.9188539,.3996328,.9113021];
const defaults={arch:'A',span:1800,chord:260,taper:190/260,foil:'G4',inc:5.99,twist:2,sweep:0,dihedral:0,tip:40,tipCamber:1,
 nose:1,shape:2.85,width:1,height:1,after:1,blend:290,wingZ:-60,crown:0,
 tailX:787,tailZ:-78,tailInc:3.42,tailChord:100,elev:.26,fin:150,rudder:31,boom:315,boomFair:0,beamFair:1,
 station:475,pivotX:-120,pivotZ:-30,nacelle:1,fillet:1,local:0,rearX:530,rearZ:-17,
 tilt:0,prop:10,rearProp:null,blades:2,rearBlades:2,v:G4,battery:850,fpga:500,packX:-96,foam:.55,infill:.035,skin:.55};
const profiles={G4:[.02,.4,.12,.025],'2412':[.02,.4,.12,0],'4412':[.04,.4,.12,0],'0012':[0,.4,.12,0],'2415':[.02,.4,.15,0],'4415':[.04,.4,.15,0]};
const hullStations=[[-519,1,-111,-113],[-515,10,-102,-122],[-500,22,-90,-134],[-460,39,-75,-150],[-400,57,-58,-166],[-315,74,-43,-180],[-210,86,-34,-188],[-75,92,-30,-191],[65,92,-29,-191],[180,90,-31,-189],[262,86,-36,-182],[312,81,-45,-174],[369,67,-58,-159],[424,44,-75,-138],[464,19,-92,-118],[477,5,-101,-109]];
// M5.18.1 • six profile anchors measured from the centreline. Each row
// specifies change in camber (% chord), camber position (% chord), section
// thickness (% chord) and washout (degrees) from the archived section.
// The blade radius is only a projected station marker, not a slipstream model.
const wingFamilies518 = {
 lift: [[1.2,2,1,-.3],[1.8,5,1.2,-.5],[.8,2,1,-.2],[.7,2,.6,-.1],[.2,0,.2,.1],[0,0,0,.3]],
 mount:[[0,0,0,0],[.2,0,.5,0],[-.8,-6,3.5,.6],[.2,0,.5,0],[0,0,0,0],[0,0,0,0]],
 wash:[[0,0,0,0],[-.6,3,.4,.7],[-1.4,6,.7,2],[-.6,3,.4,.7],[0,0,0,0],[0,0,0,0]],
 tip:  [[0,0,0,0],[0,0,0,0],[0,0,0,0],[0,0,0,0],[-.45,-1,-.2,.6],[-1.25,-6,-1,2.9]],
};
function wingAnchors518(p){
 const b=p.span/2,hub=p.station,r=p.prop*12.7;
 return [Math.min(.12*b,(hub-r)/2),hub-r,hub,hub+r,(hub+r+.90*b)/2,.9*b];
}
function corrected518(g){
 return g.sections?.some(row=>row.some(Number));
}
function profile518(p,b){
 const [m,cp,t]=profiles[p.foil],base=[100*m,100*cp,100*t,b*2/p.span*p.twist];
 const g=p.design||{},a=wingFamilies518[g.wing];
 if((!a||!g.mix)&&!corrected518(g))return base;
 const yy=[0,...wingAnchors518(p)];
 const q=yy.map((_,j)=>base.map((v,i)=>j===0?0:(a?a[j-1][i]*g.mix:0)+(g.sections?.[j-1][i]||0)));
 let j=1;
 while(j<yy.length-1 && b>yy[j])j++;
 // C1 at every interpolation knot, constant deltas beyond the last knot.
 const f=smooth((b-yy[j-1])/(yy[j]-yy[j-1]));
 return base.map((v,i)=>v+((1-f)*q[j-1][i]+f*q[j][i]));
}
function sectionWing(p,y,N=64){
 let b=Math.abs(y),u=b/(p.span/2),k=(1-Math.min(b/p.blend,1)**2)**4,l=clamp((u-.86)/.14,0,1);
 let c=p.chord*(1-(1-p.taper)*u),shift=b*Math.tan(p.sweep*rad),rise=b*Math.tan(p.dihedral*rad);
 let x0=65-c/4-320*k+118*l**3*c/190,x1=65+.75*c+135*k-28*l**4*c/190;
 let [m,cp,t,extra]=profiles[p.foil],out=[];
 let local=bump((b-p.station)/80),wash=u*p.twist*rad;
 if((p.design?.mix && wingFamilies518[p.design.wing]) || corrected518(p.design||{})){
  const [a,d,e,f]=profile518(p,b);
  m=.01*a;cp=.01*d;t=.01*e;wash=f*rad;
 }
 for(let i=0;i<N;i++){
  let q=(1+Math.cos(i*2*PI/N))/2,sg=i<N/2?1:-1,d=q<cp?cp:1-cp;
  let M=m*(1-((q-cp)/d)**2),th=Math.atan(2*m*(cp-q)/d**2);
  let h=sg*5*t*(.2969*Math.sqrt(q)-.126*q-.3516*q*q+.2843*q**3-.1036*q**4);
  let x=x0+(x1-x0)*(q-h*Math.sin(th));
  let z=c*(M+h*Math.cos(th))*(1-.68*l**4)+p.tip*l**2.35+(x-65)*Math.tan(wash);
  z+=k*(-55*(1-q)**3-59*q**4+(sg>0?12:-54)*Math.sin(PI*q));
  let ce=65-c/4+118*l**3*c/190,ct=65+c*.75-28*l**4*c/190;
  let w=clamp((x-ce)/(ct-ce),0,1);
  z+=smooth((b-35)/180)*smooth((x+190)/170)*(1-smooth((x-270)/210))*(1-smooth((Math.abs(z)-63)/230))*
    (-Math.tan(p.inc*rad)*(x-65)+extra*c*Math.sin(PI*w)**2*(1-.68*l**4)*(1+(p.tipCamber-1)*u));
  let r=bump((x+41)/93)*bump((b-146)/69)*bump((z+4)/72);
  x-=5*p.v[2]*r; z+=2*p.v[3]*r+sg*p.local*local*Math.sin(PI*q);
  out.push([x+shift,y,z+p.wingZ+rise]);
 }
 return out
}
function sectionPod(p,s,inset=0,N=48){
 let [x,w,t,b]=s; x+=Math.min(0,x+315)*(p.nose-1)+Math.max(0,x-312)*(p.after-1);
 let z=(t+b)/2,h=(t-b)/2*p.height-inset, r=bump((x+471)/143)*bump((z+116)/183);
 w=w*p.width*(1+.072*p.v[1]*r*bump(w/167))-inset; x-=8*p.v[0]*r;
 return Array.from({length:N},(_,i)=>{
  let a=i*2*PI/N,cs=Math.cos(a),sn=Math.sin(a),f=(Math.abs(cs)**p.shape+Math.abs(sn)**p.shape)**(-1/p.shape);
  return [x,w*cs*f,z+h*sn*f+p.crown*Math.max(0,sn)*bump((x-20)/350)]
 })
}
// M5.20. Keep the stock straight hinge and match the projected areas of
// the fixed panel and rudder separately. Each clipped ellipse retains a
// finite cap for the GNSS base. x is longitudinal and z is the loft axis.
function verticalLoft520(p){
 const H=p.fin, end=p.tailX+68, hinge=end+3.5;
 const shape=t=>p.finShape==="straight"?1:p.finShape==="taper"?1-.45*t:.56+.44*Math.sqrt(Math.max(0,p.finShape==='ellipse'?4*t*(1-t):1-t*t));
 const stations=(a,b,n)=>Array.from({length:n+1},(_,i)=>a+(b-a)*(.5-.5*Math.cos(PI*i/n)));
 const r=stations(.11,.97,22), fin=[...stations(0,.11,5).slice(0,-1),...r,...stations(.97,1,4).slice(1)];
 const integral=ts=>ts.slice(1).reduce((a,t,i)=>a+.5*(t-ts[i])*(shape(t)+shape(ts[i])),0);
 const fixed=110/integral(fin),moving=.86*p.rudder/integral(r);
 // 9% symmetric thickness law with an 0.8 mm trailing edge.
 function half(q,chord){
   const h=(p.finTC??9)*.05*chord*(.2969*Math.sqrt(q)-.126*q-.3516*q*q+.2843*q**3-.1015*q**4);
   return h+smooth((q-.88)/.12)*(.4-.000945*chord);
 }
 function panel(move,side,name,color){
   const sections=(move?r:fin).map(t=>{
     const f=fixed*shape(t),m=moving*shape(t),c=f+m;
     return Array.from({length:33},(_,i)=>{
       const u=.5-.5*Math.cos(PI*(i-16)/16),x=u*(move?m:f),q=(move?f+x:x)/c;
       let y=half(q,c)*Math.sign(i-16);
       if(move&&x<4)y*=Math.sqrt(Math.max(0,1-(1-x/4)**2));
       return [(move?hinge:end-f)+x,side+y,-78+H*t];
     });
   });
   // The sweep audit rotates this complete enclosing box about the hinge.
   const pts=sections.flat(),lo=[0,1,2].map(j=>Math.min(...pts.map(v=>v[j]))),hi=[0,1,2].map(j=>Math.max(...pts.map(v=>v[j])));
   return {type:'loft',name,group:move?'rudder':'tail',axis:2,family:'vertical',color,sections,
     c:lo.map((x,j)=>(x+hi[j])/2),size:lo.map((x,j)=>hi[j]-x)};
 }
 return {panel,gnssX:end-.5*fixed*shape(1)};
}
function aircraft(design,id='custom'){
 const p={...defaults,...design}; if(p.arch!=='A')p.station=p.boom;
 if(!['stock','ellipse','semi','straight','taper'].includes(p.finShape??'stock'))throw Error('Unknown vertical fin shape');
 const vertical=p.finShape&&p.finShape!=='stock'?verticalLoft520(p):null;
 const rearInches=p.rearProp??p.prop;
 if(![p.prop,rearInches].every(v=>Number.isInteger(v)&&v>=7&&v<=12)
    ||![p.blades,p.rearBlades].every(v=>v===2||v===3)) throw Error('Expected 7–12 inch rotors with 2 or 3 blades');
 if(p.arch==='B')p.pivotZ=-78;
 const parts=[],hinges={},pearl='#e1ebed',dark='#243847',cf='#273745',accent='#ff8940',teal='#168f9f',metal='#9bb4c1';
 function tube(name,group,a,b,r,color=cf,ri=0){parts.push({type:'tube',name,group,a,b,r,ri,color})}
 function box(name,group,c,size,color=dark,fillet=0,rotation=[0,0,0]){parts.push({type:'box',name,group,c,size,color,fillet,rotation})}
 parts.push({type:'loft',group:'hull',name:'Avionics_Pod',sections:hullStations.map(s=>sectionPod(p,s)),inner:hullStations.slice(2,-1).map(s=>sectionPod(p,s,3)),color:pearl});
 let semi=p.span/2, Y=[0,16,32,48,64,80,96,112,128,144,160,176,192,208,224,240,256,272,289,310,...[.38,.44,.5,.56,.63,.70,.77,.82,.86,.89,.92,.945,.965,.98,.991,1].map(q=>semi*q)];
 if(p.design)Y.push(...wingAnchors518(p)); Y=Y.sort((a,b)=>a-b).reduce((arr,y)=>!arr.length||y-arr.at(-1)>5?[...arr,y]:arr,[]);
 for(let side of [-1,1]){
  let n=side<0?'Port_':'Starboard_', y=p.station*side,b=p.boom*side;
  parts.push({type:'loft',group:'wing',name:n+'Wing',sections:Y.map(v=>sectionWing(p,v*side)),color:pearl});
  tube(n+'Tail_Boom','boom',[p.arch==='A'?72:p.pivotX,b,-78],[p.tailX+21,b,-78],8,cf,7);
  box(n+'Boom_Socket','socket',[134,b,-76],[135,24,24],teal,7);
  box(n+'Bridge_Saddle','socket',[p.rearX,b,-78],[46,48,29],dark,6);
  // The continuous carbon tube carries two fairing shells. End each shell
  // 13 mm away from the bridge saddle rather than occupying its joint.
  if(p.boomFair>0)for(const [tag,a,d] of [['Forward',245,p.rearX-36],['Aft',p.rearX+36,p.tailX-65]])
   box(n+tag+'_Boom_Fairing','socket',[(a+d)/2,b,-78],[d-a,16+p.boomFair*6,17],metal,7);
  if(p.arch==='A'){
   tube(n+'Forward_CF_Tube','arm',[p.pivotX,y,p.pivotZ],[123,y,p.pivotZ],8,cf,7);
   box(n+'Wing_Saddle','socket',[60,y,(p.pivotZ-58)/2],[135,27*p.fillet,Math.abs(p.pivotZ+58)+19],teal,8);
  }
  if(p.arch==='C')box(n+'Offset_Clevis','socket',[p.pivotX+8,y,(p.pivotZ-78)/2],[30,25,Math.abs(p.pivotZ+78)+16],teal,7);
  tube(n+'Tilt_Pivot','pivot',[p.pivotX,y-22,p.pivotZ],[p.pivotX,y+22,p.pivotZ],16,dark);
  tube(n+'Tilt_Bearing','pivot',[p.pivotX,y+22*side,p.pivotZ],[p.pivotX,y+25*side,p.pivotZ],11,accent);
  let a=p.tilt*rad,pt=d=>[p.pivotX-d*Math.cos(a),y,p.pivotZ+d*Math.sin(a)];
  tube(n+'Motor_Shaft','motor',pt(12),pt(85),10,metal);
  tube(n+'Nacelle','motor',pt(46),pt(86),16*p.nacelle,teal);
  tube(n+'Cruise_Motor','motor',pt(78),pt(102),19,dark);
  tube(n+'Motor_Bell','motor',pt(98),pt(103),18,accent);
  tube(n+'Prop_Hub','prop',pt(102),pt(120),10,dark);
  if(p.blades===2){
   for(const s of [-1,1])box(n+'Blade_'+(s>0?'Outer':'Inner'),'prop',pt(110).map((d,j)=>j===1?d+s*p.prop*6.35:d),[5,p.prop*12.7,16],cf,2,[0,a,0]);
  }else for(let j=0;j<3;j++){
   // Local blade span +Y. Intrinsic XYZ angles for R_y(tilt) R_x(azimuth).
   let t=2*PI*j/3,s=Math.sin(t),c=Math.cos(t),sa=Math.sin(a),ca=Math.cos(a),h=p.prop*6.35;
   let rot=j===0?[0,a,0]:[Math.atan2(s,ca*c),Math.asin(sa*c),Math.atan2(-sa*s,ca)];
   box(n+'Blade_'+(j+1),'prop',pt(110).map((d,k)=>d+h*[sa*s,c,ca*s][k]),[5,2*h,16],cf,2,rot);
  }
  const finX=p.tailX+13;
  if(vertical){
   parts.push(vertical.panel(false,b,n+'Vertical_Fin',pearl),vertical.panel(true,b,n+'Rudder',teal));
  }else{
   box(n+'Vertical_Fin','tail',[finX,b,-78+p.fin/2],[110,10,p.fin],pearl,4);
   box(n+'Rudder','rudder',[finX+58.5+p.rudder/2,b,-78+p.fin*.54],[p.rudder,9,p.fin*.86],teal,3);
  }
  hinges[n+'Rudder']={point:[finX+58.5,b,-78+p.fin*.54],axis:[0,0,1]};
  box(n+'Tail_Foot','socket',[p.tailX,b,-78],[60,24,23],dark,6);
  box(n+'Landing_Skid','gear',[0,84*side,-260],[378,12,16],cf,5);
  for(let i of [-1,1])box(n+(i<0?'Front':'Aft')+'_Skid_Post','gear',[i*140,84*side,-209],[30,14,107],dark,4);
 }
 const sparL=semi*.85;
 for(let [name,x,z,r,t] of [['Main_Carbon_Spar',74,-56,7,1.25],['Secondary_Carbon_Spar',156,-61,4,1]]){
  let h=z+(p.wingZ+60);
  tube(name,'spar',[x,-sparL,h],[x,sparL,h],r,cf,r-t);
 }
 let width=p.boom,rx=p.rearX;
 tube('Rear_Lift_Crossbeam','boom',[rx,-width+10,-78],[rx,width-10,-78],11,cf,9.8);
 for(let s of [-1,1])box((s<0?'Port_':'Starboard_')+'Bridge_Fairing','socket',[rx,s*width*.5,-78],[22+3*p.beamFair*p.v[5],width*.79,22],dark,9);
 box('Rear_Motor_Clamp','socket',[rx,0,-73],[50*(1+.06*p.v[4]),54,26],teal,5);
 tube('Rear_Lift_Motor','rear',[rx,0,-65],[rx,0,p.rearZ-7],18,dark);
 tube('Rear_Motor_Bell','rear',[rx,0,p.rearZ-11],[rx,0,p.rearZ-6],17,accent);
 tube('Rear_Prop_Hub','prop',[rx,0,p.rearZ-7],[rx,0,p.rearZ+7],11,dark);
 if(p.rearBlades===2){
  for(const s of [-1,1])box('Rear_Blade_'+(s>0?'Right':'Left'),'prop',[rx,s*rearInches*6.35,p.rearZ],[17,rearInches*12.7,5],cf,2);
 }else for(let j=0;j<3;j++){
  let t=2*PI*j/3,h=rearInches*6.35;
  box('Rear_Blade_'+(j+1),'prop',[rx-h*Math.sin(t),h*Math.cos(t),p.rearZ],[17,2*h,5],cf,2,[0,0,t]);
 }
 let ta=p.tailInc*rad,st=p.tailChord*(1-p.elev),ec=p.tailChord*p.elev;
 const tail=d=>[p.tailX+d*Math.cos(ta),0,p.tailZ-d*Math.sin(ta)];
 box('Horizontal_Stabilizer','tail',tail(0),[st,2*p.boom,9],pearl,4,[0,ta,0]);
 box('Elevator','elevator',tail(st/2+3.5+ec/2),[ec,2*p.boom-32,8],teal,3,[0,ta,0]);
 hinges.Elevator={point:tail(st/2+3.5),axis:[0,1,0]};
 for(let [name,c,size,color] of [
  ['Main_Battery_6S',[p.packX,0,-120],[188,80,80],accent],
  ['DC_DC_Power_Converter',[-266,0,-115],[96,62,22],'#ebbd67'],
  ['Emergency_Battery',[p.packX,0,-57],[75,30,26],'#ffd174'],
  ['ELRS_Receiver',[-110,-66,-91],[40,17,15],'#ed665a'],
  ['Raspberry_Pi_5',[218,0,-64],[88,62,35],'#20b88d'],
  ['Matek_H743_WLITE',[74,0,-78],[50,40,20],'#60b9dd'],
  ['KU5P_FPGA_Board',[218,0,-130],[164,116,48],'#10a79f']])box(name,'payload',c,size,color,3);
 box('GNSS_Base','detail',[vertical?vertical.gnssX:p.tailX+13,-width,-70+p.fin],[40,38,20],dark,4);
 box('GNSS_Compass','detail',[vertical?vertical.gnssX:p.tailX+13,-width,-54+p.fin],[32,32,12],accent,2);
 box('Camera_Yoke','camera',[74,0,-196],[44,76,28],dark,6);
 tube('Camera_Drum','camera',[74,-27,-223],[74,27,-223],23,cf);
 tube('Lens_Bezel','camera',[48,0,-223],[68,0,-223],15,metal);
 tube('Lens_Glass','camera',[45,0,-223],[48,0,-223],12,'#12728c');
 const sparFit=(typeof fitSpars==='function'?fitSpars:require('./spars.js'))(p,parts,sectionWing,p.autoSpars!==false);
 const model={id,p,parts,hinges,sparFit};
 const fixed=p.podShape&&p.podShape!=="legacy";
 const belly=applyBelly(model,fixed?{...p,duct:"off"}:p), info=belly.ductInfo;
 model.belly=belly;model.ductPaths=info.paths;
 if(fixed) dome520(model);
 return model;
}
if(typeof module!=='undefined' && module.exports) module.exports={aircraft,sectionWing,defaults,G4,G6};

// M5.18.7 symmetric pod features adapted from M5.18.1b
// Duct stations are [x, y, z, full width, full height, superellipse exponent].
// End sections lie in YZ, so area is the projected open area normal to X.
const ductExp={oval:2,soft:3.2,rect:6};
function ductSection(row,n=48) {
 const [x,y,z,w,h,e]=row;
 return Array.from({length:n},(_,i)=>{
  const t=i*2*Math.PI/n,c=Math.cos(t),s=Math.sin(t);
  const f=.5*(Math.abs(c)**e+Math.abs(s)**e)**(-1/e);
  return [x,y+w*c*f,z+h*s*f];
 });
}
function projectedArea(row){
 const a=ductSection(row,240);
 return Math.abs(a.reduce((sum,[x,y,z],i)=>{let v=a[(i+1)%a.length];return sum+y*v[2]-z*v[1]},0)/2);
}
// Slope-limited cubic Hermite interpolation, including the two user stations.
function cubicDuct(x,X,h){
 const d=X.slice(1).map((b,i)=>(h[i+1]-h[i])/(b-X[i]));
 const m=d.map((a,i)=>!i?a:a*d[i-1]<=0?0:2*a*d[i-1]/(a+d[i-1]));
 m.push(d.at(-1));let i=0;while(i<X.length-2&&X[i+1]<x)i++;
 const r=X[i+1]-X[i],t=clamp((x-X[i])/r,0,1),u=1-t;
 return h[i]+(h[i+1]-h[i])*smooth(t)+r*t*u*(u*m[i]-t*m[i+1]);
}
// On equally spaced side-view stations minimize the sum of squared slope
// changes plus a small first-difference cost. Projected accelerated gradient
// with fixed end points. No flow assumptions. An infeasible box stays visible.
function smoothRoute(z0,z1,lo,hi){
 const n=lo.length-1,init=lo.map((v,i)=>clamp(z0+i*(z1-z0)/n,v,hi[i]));
 init[0]=z0;init[n]=z1;
 let y=init.slice(),z=init.slice(),buf=init.slice();
 const lap=new Float64Array(n+1);
 for(let j=0;j<450;j++){
   const beta=j/(j+3);
   for(let i=1;i<n;i++)lap[i]=2*y[i]-y[i-1]-y[i+1];
   for(let i=1;i<n;i++){
    let grad=2.014*lap[i]-lap[i+1]-lap[i-1];
    buf[i]=clamp(y[i]-.061*grad,lo[i],hi[i]);
    y[i]=buf[i]+beta*(buf[i]-z[i]);
   }
   let tmp=z;z=buf;buf=tmp;
 }
 return z;
}
function applyDuct(model,g,{ringAt,shellZ}){
 const hull=model.parts.find(p=>p.group==='hull'),twin=g.duct==='twin',scoop=g.duct==='scoop',
  a=g.camX,exitX=a+g.outDX,startX=scoop?a-102:-546,L=exitX-startX,tSplit=g.splitPct/100;
 const warnings=[],metrics=[],paths=[],hits=[],issues=new Set(),n=48;
 const W=g.inW,H=g.inH,R=ductExp[g.inShape],B=ductExp[g.boreShape],E=ductExp[g.outShape];
 const mix=(a,b,t)=>a+(b-a)*t,mm=x=>x.toFixed(1)+' mm';
 const add=(name,sections,color='#18aea1')=>model.parts.push({name,group:'duct',family:'duct',type:'loft',color,open:true,sections});
 const inlet=[startX,0,-112,W,H,R];
 if(!scoop){
  // New rolled mouth follows the requested opening. Expand the shoulder to
  // the actual section and blend it back to the original nose over 64 mm.
  const ring=hull.sections[3],adj=hull.sections[2];
  const lip=[[-546,0,-112,W+9,H+9,R],[-539,0,-112,W+14,H+14,R]];
  const shoulder=Math.max(-530, Math.min(-498,ring[0][0]-10));
  hull.sections=[...lip.map(r=>ductSection(r)),ductSection([shoulder,0,-112,Math.max(W+20,adj[0][1]*2),
     Math.max(H+20,adj[12][2]-adj[36][2]),(R+model.p.shape)*.5]),ring,...hull.sections.slice(4)];
  if(hull.sections.some((r,i)=>i&&r[0][0]<=hull.sections[i-1][0][0]))throw Error('nose loft order');
  hull.open=true;
 }
 // Lower envelope sampled at the requested station. Fall back to the keel
 // outside the skin for deliberate out-of-bounds trials and flag later.
 function floorAt(x,y){
  const r=shellZ(x,y);return Number.isFinite(r)?r:ringAt(x,hull.sections)[36][2];
 }
 const z0=scoop?floorAt(startX,54-W/2-3)-H/2-5:-112;
 const z1=floorAt(exitX,twin||scoop?Math.max(0,g.outY-g.outW/2-3):0)-g.outH/2-5;
 const spanT=[0,g.aX/100,g.bX/100,1];
 const lateral=t=>g.route==='manual'&&!scoop?cubicDuct(t,spanT,[0,g.aY,g.bY,0]):0;
 const boxes=[];
 for(let p of model.parts){
  if(!['payload','camera','fins','gear','spar'].includes(p.group))continue;
  const bounds=[0,1,2].map(j=>{
   if(p.type==='box')return [p.c[j]-p.size[j]/2,p.c[j]+p.size[j]/2];
   if(p.type==='tube'){
    const r=p.a[j]===p.b[j]?p.r:p.r*Math.sqrt(Math.max(0,1-(p.a[j]-p.b[j])**2/p.a.reduce((u,x,k)=>u+(x-p.b[k])**2,0)));
    return [Math.min(p.a[j],p.b[j])-r,Math.max(p.a[j],p.b[j])+r];
   }
   const a=p.sections.flat().map(v=>v[j]);return [Math.min(...a),Math.max(...a)];
  });
  boxes.push({p,bounds})
 }
 const N=96,isLine=g.route==='line'&&!scoop;
 const common=t=>{let f=smooth(t/.22);return [mix(W,g.boreW,f),mix(H,g.boreH,f),mix(R,B,f)]};
 // A single outlet uses the full trunk. The paired version splits the trunk
 // into two half-width branches at the requested station.
 function plan(t,branch){
  let x=startX+L*t,[w,h,e]=common(t),y=lateral(t);
  if(scoop){
    const q=smooth((t-.56)/.44);
    y=branch*mix(54,g.outY,q);
  }else if(branch){
    const q=clamp((t-tSplit)/(1-tSplit),0,1);
    w*=.5;
    y+=branch*mix(w*.31,g.outY,isLine?q:smooth(q));
  }
  if(!twin||branch){
   let q=smooth(twin?(t-tSplit)/(1-tSplit):(t-.72)/.28);
   w=mix(w,g.outW,q);h=mix(h,g.outH,q);e=mix(e,E,q);
  }
  return [x,y,0,w,h,e]
 }
 const atT=t=>scoop||twin&&t>tSplit?[-1,1].map(s=>plan(t,s)):[plan(t,0)];
 let constrained=false;
 const lo=[],hi=[];
 if(!scoop&&g.route==='arc'){
  for(let i=0;i<=N;i++){
   const t=i/N;let low=-Infinity,high=0;
   for(const [x,y,_,w,h] of atT(t)){
    const floor=Math.max(floorAt(x,y-w*.43),floorAt(x,y+w*.43));
    let min=floor+h/2+3.4;
    const last=smooth((x-Math.max(a+26,exitX-47))/Math.min(g.outDX-26,47));
    low=Math.max(low,mix(min,z1,last));
    for(const {p,bounds:[[a,b],[c,d],[bottom,top]]} of boxes){
     if(x<a-6||x>b+6||y+w/2<c-1||y-w/2>d+1)continue;
     if(p.group==='payload')high=Math.min(high,bottom-h/2-2.6);
     if(p.group==='camera')low=Math.max(low,top+h/2+2.6);
    }
   }
   if(high<low){constrained=true;high=low=(high+low)*.5}
   lo.push(low);hi.push(high);
  }
 }
 const solved=lo.length?smoothRoute(z0,z1,lo,hi):null;
 function station(t,branch){
  let row=plan(t,branch),[x,y,_,w,h]=row;
  const u=t*N,j=Math.min(N-1,Math.floor(u));
  row[2]=scoop?mix(mix(z0,floorAt(x,y)-h*.34,smooth(t/.22)),z1,smooth((t-.74)/.26)):
   solved?mix(solved[j],solved[j+1],u-j):
   isLine?mix(z0,z1,t):cubicDuct(t,spanT,[z0,g.aZ,g.bZ,z1]);
  return row;
 }
 function routeRows(l,r,side){
  const ts=Array.from({length:N-1},(_,i)=>(i+1)/N);
  if(g.route==='manual'&&!scoop)for(const t of spanT.slice(1,3))if(!ts.some(v=>Math.abs(t-v)<.0001))ts.push(t);
  return [l,...ts.filter(t=>t>l+.0001&&t<r-.0001).sort((x,y)=>x-y),r].map(t=>station(t,side));
 }
 let minGap=Infinity,overhang=false,below=false,yokeGap=Infinity,splitOverlap=false;
 function check(row,prev){
  const [x,y,z,w,h]=row;
  const r=ringAt(x,hull.sections);
  let flags=[];
  if(Math.abs(y)+w/2>r[0][1]+.6&&x>startX+1.5){overhang=true;flags.push('edge')}
  if(!scoop&&x>startX+9&&x<=Math.max(a+24,exitX-50)&&z-h/2<floorAt(x,y)-.1){below=true;flags.push('skin')}
  // Segment AABBs include the sweep between consecutive stations.
  for(const {p,bounds} of boxes){
   const dist=[0,1,2].map(k=>{
    const rr=k===0?0:Math.max(row[k+2],prev[k+2])/2;
    return Math.max(0,bounds[k][0]-Math.max(row[k],prev[k])-rr,Math.min(row[k],prev[k])-rr-bounds[k][1]);
   });
   const d=Math.hypot(...dist);
   if(p.group==='payload')minGap=Math.min(minGap,d);
   if(p.group==='camera')yokeGap=Math.min(yokeGap,d);
   if(d<.05){
    const label=p.group==='fins'?'belly fins':p.group==='camera'?'camera assembly':p.name.replaceAll('_',' ');
    issues.add(label);flags.push(label)
   }
  }
  if(flags.length)hits.push(row.slice(0,3));
 }
 function passage(name,rows){
  paths.push(rows);
  rows.forEach((r,i)=>check(r,rows[Math.max(i-1,0)]));
  add(name,rows.map(r=>ductSection(r)));
 }
 function rim(name,row,dir){
  const [x,y,z,w,h,e]=row;
  add(name,[[0,0,0],[1,1.2,1.2],[0,3,3],[-3,3.3,3.3]].map(([a,b,c])=>ductSection([x+dir*a,y,z,w+b,h+c,e])),'#ff9950');
 }
 if(!scoop)passage('Nose_Plenum',routeRows(0,twin?tSplit:1,0));
 if(twin||scoop)for(let sign of [-1,1]){
  const name=sign===1?'Starboard_':'Port_',rows=routeRows(twin?tSplit:0,1,sign);
  passage(name+'Bypass',rows);rim(name+'Exit_Lip',rows.at(-1),1);
  if(scoop)rim(name+'Scoop_Lip',rows[0],-1);
 }else rim('Camera_Outlet_Lip',paths[0].at(-1),1);
 if(twin||scoop){
  const a=paths.at(-1),b=paths.at(-2);
  splitOverlap=a.at(-1)[1]-b.at(-1)[1]<a.at(-1)[3]+6;
 }
 // Bound local skin apertures. Keep inadvertent intersections farther
 // upstream intact so they remain visible as review items.
 hull.mouthRails=paths.map(path=>path.filter(row=>scoop||row[0]>=a+6)).filter(path=>path.length>1);
 for(const [i,path] of paths.entries()){
    if(twin&&i===0)continue;
    const rows=path.filter(r=>scoop||r[0]>=exitX-64).map(([x,y,z,w,h,e])=>{
      const top=Math.max(z+h/2+3.6,floorAt(x,y)+4);
      const bottom=z-h/2-3.6;
      return ductSection([x,y,(top+bottom)/2,w+7.2,top-bottom,e]);
    });
    model.parts.push({name:'Passage_Surround_'+i,group:'collar',family:'duct',type:'loft',color:'#79aab3',open:true,sections:rows});
 }
 const first=paths[0][0],end=paths.at(-1).at(-1);
 const areaIn=projectedArea(first)*(scoop?2:1),areaOut=projectedArea(end)*(twin||scoop?2:1);
 const run=path=>path.slice(1).reduce((s,r,i)=>s+Math.hypot(...r.slice(0,3).map((v,j)=>v-path[i][j])),0);
 const length=twin?run(paths[0])+Math.max(...paths.slice(1).map(run)):Math.max(...paths.map(run));
 metrics.push(['Inlet area',Math.round(areaIn)+' mm²'],['Exit area, total',Math.round(areaOut)+' mm²'],
  ['Exit / inlet',(areaOut/areaIn).toFixed(2)+' ×'],['Longest path',mm(length)],['Exit station',mm(exitX)],
  ['Payload gap',mm(minGap)],['Camera gap',mm(yokeGap)]);
 if(constrained)warnings.push('Duct height exceeds the available corridor at some stations. Reduce the bore or recess.');
 if(overhang)warnings.push('Duct extends past the side of the pod. Check the width or the lateral offset.');
 if(below)warnings.push('Duct crosses the belly ahead of the intended exit. Inspect the side view.');
 if(splitOverlap)warnings.push('Duct outlets or branches overlap. Increase spacing or decrease exit width.');
 if(issues.size)warnings.push('Possible duct overlap with '+[...issues].join(', ')+'. Inspect the highlighted route.');
 else if(Math.min(minGap,yokeGap)<1.5)warnings.push('Duct wall allowance at the camera or payload is below 1.5 mm.');
 return {minGap,yokeGap,issues:[...issues],below,overhang,metrics,warnings,paths,hits,areaIn,areaOut,length,startX,exitX,first,end,splitOverlap,constrained};
}

// M5.18.1b. Absolute CAD stations run from nose to tail (+X aft, dimensions mm).
function applyBelly(model,g){
  const {parts}=model,find=n=>parts.find(p=>p.name===n),hull=find('Avionics_Pod');
  const {camX=74,cam=0,tiltCam=0,duct='off',finX=230,fins=0,toe=0,finH=12,finL=65,finSweep=24}=g;
  const warnings=[], cameraMetrics=[],finsMetrics=[],deg=Math.PI/180;
  const label=(v,n=1)=>v.toFixed(n)+' mm',mix=(a,b,t)=>a+(b-a)*t;
  const smooth=t=>(t=Math.min(1,Math.max(t,0)),t*t*(3-2*t));
  function loft(name,family,sections,color){
    const p={type:'loft',name,group:family,family,sections,open:false,color};
    parts.push(p);return p;
  }
  function ring([x,y,h,w,r],n=32,ex=3.2){
    return Array.from({length:n},(_,i)=>{
      const a=i*2*Math.PI/n,u=Math.cos(a),v=Math.sin(a),f=(Math.abs(u)**ex+Math.abs(v)**ex)**(-1/ex);
      return [x,y+w*u*f,h+r*v*f];
    });
  }
  // Interpolate the hull currently on the model, including the integrated
  // aft mount, the moving pocket and any later nose replacement. Use the
  // outermost crossing when a rounded inlet lip doubles back along X.
  function bracket(x,rings){
    let i=rings.length-1;
    while(i>0&&rings[i-1][0][0]>x)i--;
    if(i===0||x>=rings.at(-1)[0][0]){
      const r=rings[i];return [r,r,0];
    }
    const a=rings[i-1],b=rings[i],d=b[0][0]-a[0][0];
    return [a,b,d>0?(x-a[0][0])/d:0];
  }
  function ringAt(x,rings=hull.sections){
    const [a,b,t]=bracket(x,rings);
    return a.map((p,i)=>[x,mix(p[1],b[i][1],t),mix(p[2],b[i][2],t)]);
  }
  function shellZ(x,y=0,rings=hull.sections){
    const [a,b,t]=bracket(x,rings),n=a.length;
    // Bilinear section interpolation, lower half only. Requests outside
    // the local hull width are deliberately reported as missing.
    let y0=mix(a[n/2][1],b[n/2][1],t);
    for(let i=n/2;i<n;i++){
      const j=(i+1)%n,y1=mix(a[j][1],b[j][1],t);
      if(y>=y0-1e-8&&y<=y1+1e-8&&y1>y0)
        return mix(mix(a[i][2],b[i][2],t),mix(a[j][2],b[j][2],t),(y-y0)/(y1-y0));
      y0=y1;
    }
    return Infinity;
  }
  const halfWidth=x=>{const [a,b,t]=bracket(x,hull.sections);return mix(a[0][1],b[0][1],t)};
  const box=p=>[p.c.map((v,j)=>v-p.size[j]/2),p.c.map((v,j)=>v+p.size[j]/2)];
  const bounds=pts=>[0,1].map(k=>[0,1,2].map(j=>(k?Math.max:Math.min)(...pts.map(v=>v[j]))));
  const margin=(a,b)=>Math.max(...a[0].map((v,j)=>Math.max(v-b[1][j],b[0][j]-a[1][j])));
  const drum=find('Camera_Drum'),origin=drum.a[0],yoke=find('Camera_Yoke');
  // Carry the pivot at fixed stand-off from the UNRECESSED pod. Lifting
  // the camera should only apply the requested delta once.
  const z=drum.a[2]+(shellZ(camX)-shellZ(origin))+cam;
  const recess=Math.max(0,cam-4),newCamera=camX!==origin||cam!==0||tiltCam!==0||duct!=='off';
  const skid=find('Port_Landing_Skid'),ground=skid.c[2]-skid.size[2]/2;
  const s=Math.sin(tiltCam*deg),c=Math.cos(tiltCam*deg);
  if(recess>0){
    function pocket(rings){
      const add=[-80,-70,-60,-50,-42,-35,-26,-18,-9,0,10,19,27,33,40,47,56]
        .map(v=>v+camX).filter(x=>!rings.some(r=>Math.abs(r[0][0]-x)<.15));
      return [...rings,...add.map(x=>ringAt(x,rings))].sort((a,b)=>a[0][0]-b[0][0])
        .map(r=>r.map(([x,y,h],j)=>{
          if(j<=r.length/2)return [x,y,h];
          const d=x-camX,limit=Math.min(68,r[0][1]-1);
          const w=smooth((d+80)/45)*smooth((56-d)/29)*smooth((limit-Math.abs(y))/Math.max(1,limit-38));
          return [x,y,h+recess*w];
        }));
    }
    hull.sections=pocket(hull.sections);
    if(hull.inner)hull.inner=pocket(hull.inner);
  }
  if(newCamera){
    const top=shellZ(camX)+4;
    Object.assign(yoke,{c:[camX,0,top-2],size:[36,76,5],fillet:2});
    for(const sign of [-1,1]){
      const side=sign<0?'Port':'Starboard';
      parts.push({type:'box',name:side+'_Camera_Cheek',group:'camera',c:[camX,sign*33,(z-10+top)/2],
        size:[26,9.4,top-z+10],fillet:2.7,rotation:[0,0,0],color:'#283f51'});
      parts.push({type:'tube',name:side+'_Camera_Trunnion',group:'camera',a:[camX,sign*26,z],
        b:[camX,sign*34,z],r:7,ri:0,color:'#ff914d'});
    }
    drum.a[0]=drum.b[0]=camX;drum.a[2]=drum.b[2]=z;
    for(const p of [find('Lens_Bezel'),find('Lens_Glass')])for(const k of ['a','b']){
      const d=origin-p[k][0];p[k]=[camX-d*c,0,z-d*s];
    }
    for(const p of parts)if(p.group==='camera')p.family='camera';
  }
  const sweepR=Math.max(Math.hypot(29,12),Math.hypot(26,15));
  const now=z-Math.max(drum.r,29*s+12*c,26*s+15*c)-ground,sweep=z-sweepR-ground;
  cameraMetrics.push(['Pivot X',label(camX,0)],['Skid plane gap',label(now)],['Minimum over 90°',label(sweep)]);
  if(recess>0)cameraMetrics.push(['Belly recess',label(recess)]);
  if(sweep<10)warnings.push('Less than 10 mm of static clearance at full camera sweep. Check skid flex.');
  if(camX-sweepR<skid.c[0]-skid.size[0]/2||camX+drum.r>skid.c[0]+skid.size[0]/2)
    warnings.push('The camera extends past the skid footprint. A pitched landing can reduce the level ground gap.');
  // Sweep volumes for the camera and lens, plus the mounting frame.
  const cameraBounds=[box(yoke),[[camX-23,-27,z-23],[camX+23,27,z+23]],
    [[camX-sweepR,-15,z-sweepR],[camX+15,15,z+15]]];
  if(newCamera){
    for(const p of parts.filter(p=>p.name.endsWith('Camera_Cheek')))cameraBounds.push(box(p));
    cameraBounds.push([[camX-7,-39,z-7],[camX+7,39,z+7]]);
  }
  // Screen electronics and inner shell intersections in the patch around
  // the camera. Flat electronics envelopes include their mounting volume.
  let packGap=Infinity,nearest='';
  for(const p of parts.filter(p=>p.group==='payload')){
    const b=box(p);
    for(const a of cameraBounds)if(margin(a,b)<packGap){packGap=margin(a,b);nearest=p.name}
    const lo=Math.max(camX-80,b[0][0]),hi=Math.min(camX+56,b[1][0]);
    if(!recess||!hull.inner||lo>=hi)continue;
    const y=Math.max(b[0][1],Math.min(0,b[1][1]));
    if(Math.abs(y)>68)continue;
    for(const x of [lo,hi,...hull.inner.map(r=>r[0][0]).filter(v=>v>lo&&v<hi)]){
      const h=shellZ(x,y,hull.inner);
      if(Number.isFinite(h)&&b[0][2]-h<packGap){packGap=b[0][2]-h;nearest=p.name}
    }
  }
  cameraMetrics.push(['Payload margin',label(packGap)]);
  if(packGap<2)warnings.push('Camera mount or recess has less than 2 mm to '+nearest.replaceAll('_',' ')+'. Review fit.');
  const cameraPoint=[camX,0,z];
  let fairBounds=[];
  let ductInfo={metrics:[],warnings:[],paths:[]};
  if(duct==='fair'){
    // Smooth camera boat-tail, carried with the camera at every station.
    const rows=[[26,22,0],[33,26,.01],[45,26,.08],[63,24,.26],[85,20,.52],
      [107,15,.77],[122,10,.90],[135,6,.965],[142,1,.995]].map(([d,w,t])=>{
        const x=camX+d,h=shellZ(x),top=h+5,low=mix(z-17,h-1,t);
        return ring([x,0,(top+low)/2,Math.min(w,.85*halfWidth(x)),(top-low)/2]);
      });
    loft('Camera_Afterbody','duct',rows,'#a8c3d0');
    fairBounds=rows.slice(1).map((r,i)=>bounds([...r,...rows[i]]));
    ductInfo.metrics.push(['Fairing length','116 mm']);
  }
  // Vane mid-chord stays at an absolute body station regardless of camera
  // position or passage choice. Reduce outer spacing near the taper.
  const vanes=[];
  let finPoint=[finX,0,shellZ(finX)];
  let finGaps={}; if(fins){
    const ys=[[],[0],[-29,29],[-40,0,40],[-54,-18,18,54]][fins];
    const skew=finH*Math.tan(finSweep*deg);
    let gap=Infinity,compressed=false,camGap=Infinity,fairGap=Infinity,gearGap=Infinity;
    const gear=parts.filter(p=>p.group==='gear').map(box);
    for(const [i,y0] of ys.entries()){
      const a=(y0<0?-1:1)*toe*deg,co=Math.cos(a),si=Math.sin(a);
      const vectors=[0,.24,.52,.76,.9,.97,1].map(v=>Array.from({length:48},(_,j)=>{
        const t=j*Math.PI/24,q=(1+Math.cos(t))/2;
        const u=(q-.5)*(finL-v*Math.min(.36*finL,skew*.8+finL*.12))+skew*v*.58;
        const h=Math.sin(t)*(2.9-1.25*q)*(1-.32*v**6);
        return [finX+u*co-h*si,u*si+h*co,v];
      }));
      const room=Math.min(...vectors.flat().map(([x,dy])=>halfWidth(x)-Math.abs(dy)-5));
      const cy=Math.sign(y0)*Math.min(Math.abs(y0),Math.max(0,room));
      if(cy!==y0)compressed=true;
      const rows=vectors.map(r=>r.map(([x,dy,v])=>{
        const y=cy+dy,zf=shellZ(x,y)+2*(1-v)-finH*v;
        gap=Math.min(gap,zf-ground);return [x,y,zf];
      }));
      const part=loft('Belly_Vane_'+(i+1),'fins',rows,'#007e8d');vanes.push(part);
      for(let j=0;j<24;j++){
        // Chordwise strips avoid treating the entire swept fin as solid.
        const slab=bounds(rows.flatMap(r=>[r[j],r[j+1],r[(48-j)%48],r[47-j]]));
        for(const b of cameraBounds)camGap=Math.min(camGap,margin(b,slab));
        for(const b of fairBounds)fairGap=Math.min(fairGap,margin(b,slab));
        for(const b of gear)gearGap=Math.min(gearGap,margin(b,slab));
      }
    }
    finGaps={camGap,fairGap,gearGap}; const mid=vanes.at(-1).sections[2];
    finPoint=mid[12].map((v,j)=>(v+mid[36][j])/2);
    finsMetrics.push(['Vane centre X',label(finX,0)],['Vane to ground',label(gap)],['Lateral spacing',compressed?'Narrowed':'Nominal']);
    if(camGap<1)warnings.push('Belly fins approach the camera sweep or mount. Move the vane group or camera.');
    if(fairGap<1)warnings.push('Belly fins overlap the camera afterbody envelope. Check the vane station.');
    if(gearGap<1)warnings.push('Belly fins approach the skid hardware. Review the vane station or toe.');
  }
  if(['scoop','nose','twin'].includes(duct))ductInfo=applyDuct(model,g,{ringAt,shellZ,ring});
  warnings.push(...ductInfo.warnings);
  // Check upper and central meridional rays along the entire forward sightline.
  const lens=find('Lens_Glass').a;
  function blocked(offset){
    const a=(offset-tiltCam)*deg,dx=Math.cos(a),dz=Math.sin(a);
    for(let d=0;d<=1000;d+=2){
      const x=lens[0]-d*dx,h=lens[2]+d*dz;
      if(x<hull.sections[0][0][0])break;
      if(h>=shellZ(x))return 'Pod in view';
      if(h<ground-2&&dz<=0)break;
    }
    return 'Clear of pod';
  }
  const upper=blocked(20),central=blocked(0);
  cameraMetrics.push(['Upper ray at +20°',upper]);
  if(central==='Pod in view')warnings.push('The pod clips the camera centre ray. Tilt down or move the mount forward.');
  else if(upper==='Pod in view')warnings.push('The pod clips the upper ray of a 40° vertical field. Tilt the camera down to clear it.');
  const ductMetrics=ductInfo.metrics,metrics=[...cameraMetrics,...ductMetrics,...finsMetrics];
  return {...finGaps,packGap,sweep,metrics,warnings,cameraMetrics,ductMetrics,finsMetrics,ductInfo,cameraPoint,finPoint};
}

function dome520(model){
 const bank=typeof podBank520==='undefined'?require('./pod520.json'):podBank520;
 const spec=bank[model.p.podShape];
 const hull=model.parts.find(a=>a.group==='hull');
 hull.sections=bank.hull;
 if(spec.mounts){
   model.parts=model.parts.filter(a=>!a.name.endsWith('_Camera_Cheek'));
   model.parts.push(...bank.fairings);
 }
 model.ductPaths=model.belly.ductInfo.paths=spec.paths;
 spec.paths.forEach((r,i)=>model.parts.push({type:'loft',group:'duct',family:'duct',open:true,
    name:['Nose_Plenum','Port_Bypass','Starboard_Bypass'][i],sections:r.map(a=>ductSection(a)),color:'#16b7af'}));
}
