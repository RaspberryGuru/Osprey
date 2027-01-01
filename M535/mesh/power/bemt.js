// Osprey M5.18.2. Cruise only. Blade dimensions in the UIUC r/R, c/R,
// beta[deg] convention. The analytical polar is a screening assumption.
function syntheticProp(diameter,pitch,blades,camberPct=3.75*Math.PI/3.6) {
  if(!Number.isFinite(camberPct)||camberPct<0||camberPct>5)throw RangeError('Expected 0–5 percent mean-line camber.');
  if(!Number.isFinite(diameter)||diameter<7||diameter>12||
     !Number.isFinite(pitch)||pitch<=0||![2,3].includes(blades))
    throw RangeError('Expected a 7–12 inch diameter, positive pitch and two or three blades.');
  // Generic planform, equal chord and pitch schedules for both blade counts.
  // Unload the blade root and outer tip, retain nominal pitch at 75% radius.
  const profile=[[.16,.092,.56],[.20,.121,.68],[.25,.144,.79],[.30,.161,.88],
   [.40,.177,.96],[.50,.176,1],[.60,.165,1],[.70,.151,1],[.75,.141,1],
   [.80,.129,1],[.85,.116,.99],[.90,.097,.98],[.95,.069,.96],[.98,.042,.95],[1,.012,.94]];
  const geometry=profile.map(([s,c,p])=>[s,c,Math.atan(pitch*p/(Math.PI*diameter*s))*180/Math.PI]);
  return {id:'analytical-'+diameter+'x'+pitch+'x'+blades,
    name:'Generic '+diameter+' × '+pitch+' · '+blades+' blades',
    source:'Analytical',diameter,pitch,blades,camberPct,geometry,curves:[]};
}

function bladeElement(prop,rpm,speed,rho,count=24){
  const D=(prop.diameterIn??prop.diameter)*.0254,R=.5*D,B=prop.blades,geom=prop.geometry;
  const pi=Math.PI,deg=pi/180,omega=rpm*pi/30,mu=1.81e-5;
  if(![D,rpm,speed,rho].every(v=>Number.isFinite(v)&&v>0)||!Number.isInteger(B)||B<1||
     !Number.isInteger(count)||count<4||count>512)throw RangeError('Expected positive cruise conditions and 4–512 annuli.');
  if(!Array.isArray(geom)||geom.length<2||geom.some((v,j)=>
    v.length<3||!Number.isFinite(v[0]+v[1]+v[2])||v[0]<0||v[0]>1.0001||
    v[1]<0||(j>0&&v[0]<=geom[j-1][0])))
    throw RangeError('Missing or invalid r/R, c/R, beta geometry.');
  const start=Math.max(.1,geom[0][0]),end=Math.min(1,geom.at(-1)[0]),dr=R*(end-start)/count;
  if(!(dr>0))throw RangeError('No active blade span.');
  const hub=start*R,outer=end*R;
  const rings=[],warnings=[];
  let thrust=0,torque=0,converged=true,maxError=0,stall=0,brake=0,lowRe=0,j=1;
  for(let i=0;i<count;i++){
    const r0=hub+dr*i,r1=hub+dr*(i+1),r=(r0+r1)/2,s=r/R;
    while(j<geom.length-1&&s>geom[j][0])j++;
    const a=geom[j-1],b=geom[j],f=(s-a[0])/(b[0]-a[0]);
    const chord=R*(a[1]+f*(b[1]-a[1])),beta=a[2]+f*(b[2]-a[2]);
    const U=omega*r,sigma=B*chord/(2*pi*r),tipK=.5*B*(outer-r)/r,rootK=.5*B*(r-hub)/hub;
    // Uninduced relative speed sets the polar parameters. Each annulus
    // reports the final induced Reynolds number as a separate diagnostic.
    const preRe=Math.max(1e4,Math.min(4e5,rho*Math.sqrt(speed*speed+U*U)*chord/mu));
    const u=Math.log(preRe/1e5),slope=5.55+.16*u,limit=1.08+.085*u;
    // Parabolic mean line y/c=4m(x/c)(1−x/c), thin-airfoil zero-lift angle −2m rad.
    const zeroLift=prop.source==='Analytical'?-2*prop.camberPct/100/deg:-3.75,cd0=.024*Math.pow(1e5/preRe,.36);
    let lo=0,hi=pi*.5,phi,sn,cs,F,k,cn,ct,alpha,cl,cd;
    // Propeller sign convention. Flow accelerates downstream by vi and
    // acquires vt in the direction of rotation. At a root of this residual
    // both axial and angular momentum balance the blade forces.
    for(let it=0;it<30;it++){
      phi=(lo+hi)*.5;sn=Math.sin(phi);cs=Math.cos(phi);
      F=Math.max(1e-5,4/(pi*pi)*Math.acos(Math.exp(-tipK/sn))*Math.acos(Math.exp(-rootK/sn)));
      k=.25*sigma/F;
      alpha=beta*deg-phi;
      const effective=alpha-zeroLift*deg,raw=slope*effective,v=raw/limit,v3=v*v*v;
      cl=raw/Math.pow(1+v3*v3,1/6);
      cd=cd0+.020*cl*cl;
      if(Math.abs(effective)>12*deg){
        const t=Math.min(1,(Math.abs(effective)/deg-12)/20),w=t*t*(3-2*t);
        cl+=w*(1.05*Math.sin(2*alpha)-cl);
        cd+=w*(cd0+1.82*Math.sin(alpha)**2-cd);
      }
      cn=cl*cs-cd*sn;ct=cl*sn+cd*cs;
      const residual=U*(sn*sn-k*cn)-speed*(sn*cs+k*ct);
      if(residual>0)hi=phi;else lo=phi;
    }
    // Projection along the relative flow avoids a 0/0 near zero thrust.
    const W=(speed*sn+U*cs)/(1+k*cd/sn),axial=W*sn,vi=axial-speed,vt=U-W*cs;
    const re=rho*W*chord/mu;
    const q=.5*rho*W*W*chord*B*dr,dT=q*cn,dQ=q*ct*r;
    const md=4*pi*r*rho*F*axial*dr;
    const err=Math.max(Math.abs(dT-md*vi),Math.abs(dQ/r-md*vt))/Math.max(1e-6,q);
    maxError=Math.max(maxError,err);
    if(!Number.isFinite(err)||err>2e-5||!(axial>0))converged=false;
    if(Math.abs(alpha/deg-zeroLift)>12)stall++;
    if(vi<-.5*speed)brake++;
    if(re<25000)lowRe++;
    thrust+=dT;torque+=dQ;
    rings.push({r0,r1,r,dT,dQ,vi,vt,chord,beta,alpha:alpha/deg,re,F,cl,cd});
  }
  if(!converged)warnings.push('Blade-element momentum residual exceeds tolerance.');
  if(brake)warnings.push('Deep braking on '+brake+' annuli. Induction estimates unreliable.');
  if(stall)warnings.push('Post-stall polar blend on '+stall+' of '+count+' annuli.');
  if(lowRe>count/4)warnings.push('Low Reynolds number on more than a quarter of the blade.');
  const power=torque*omega,tipMach=Math.hypot(speed,omega*R)/343;
  if(tipMach>.65)warnings.push('Tip Mach above 0.65. Compressibility omitted.');
  if(thrust<=0||power<=0)warnings.push('Outside powered positive-thrust operation.');
  return {thrust,torque,power,converged,rings,warnings,maxError,tipMach,stall,brake};
}
