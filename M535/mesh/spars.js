// M5.15.1: constrained fit for the two straight, spanwise carbon tubes.
// Units mm. Two independent wing descriptions are checked, including the
// ends of the spans. A grid miss is a HOLD for review, never an impossibility proof.
function fitSpars(p, parts, sectionWing, auto=true) {
  const bore=.30, minCover=.8, minGap=.5, minSep=60, seam=-84;
  const rods=parts.filter(o=>o.group==='spar');
  if(rods.length!==2 || rods.some(t=>t.a[0]!==t.b[0] || t.a[2]!==t.b[2] ||
      t.a[1]!==-t.b[1] || !(t.b[1]>0)) || rods[0].b[1]!==rods[1].b[1])
    throw Error('Expected two straight, parallel full-span tubes');
  const end=rods[0].b[1];
  const original=rods.map(t=>({x:t.a[0],z:t.a[2],r:t.r}));
  const cf=parts.filter(o=>o.type==='tube' && ['boom','arm'].includes(o.group));
  const payload=parts.filter(o=>o.group==='payload');
  const wing=parts.find(o=>o.group==='wing' && o.sections.at(-1)[0][1]>0);
  const rings=wing.sections;
  if(rings.at(-1)[0][1]<end) throw Error('Wing shorter than full spar');
  // Rotor tilt animation and camera changes do not change any fit inputs.
  // Restrict memoization to this generator and the exact geometry parameters.
  const {
    tilt,prop,frontProp,rearProp,frontBlades,rearBlades,foam,skin,infill,battery,fpga,...geom
  }=p;
  const key=JSON.stringify([auto,geom,rods,cf,payload]);
  const memo=fitSpars.memo || (fitSpars.memo=new Map());
  function apply(result){
    if(result.changed)result.axes.forEach((a,i)=>{
      for(const v of [rods[i].a,rods[i].b]){v[0]=a.x;v[2]=a.z}
    });
    return result;
  }
  if(memo.has(key))return apply(JSON.parse(memo.get(key)));
  // The current wing generator mirrors the port and starboard wings exactly.
  // Retain the polygon edges for an exact circle-to-segment distance at each cut.
  const rows=[];
  let x0=-Infinity,x1=Infinity,z0=seam,z1=Infinity;
  function add(y,poly) {
    const edges=new Float64Array(poly.length*5);
    let lo=Infinity,hi=-Infinity,bot=Infinity,top=-Infinity;
    for(let i=0;i<poly.length;i++){
      const a=poly[i],b=poly[(i+1)%poly.length],dx=b[0]-a[0],dz=b[2]-a[2],k=i*5;
      edges[k]=a[0]; edges[k+1]=a[2];edges[k+2]=dx;edges[k+3]=dz;
      edges[k+4]=1/Math.max(dx*dx+dz*dz,1.e-20);
      lo=Math.min(lo,a[0]); hi=Math.max(hi,a[0]);
      bot=Math.min(bot,a[2]); top=Math.max(top,a[2]);
    }
    x0=Math.max(lo,x0);x1=Math.min(hi,x1);z0=Math.max(bot,z0);z1=Math.min(top,z1);
    rows.push({edges,y});
  }
  // Actual station loft and its midpoints, with interpolation at the end.
  add(0,rings[0]);
  for(let i=1;i<rings.length;i++){
    const a=rings[i-1],b=rings[i],u=a[0][1],v=b[0][1],w=Math.min(v,end);
    for(const y of [w,(u+w)/2]) {
      const t=(y-u)/(v-u);
      add(y,y===v?b:a.map((pt,j)=>[pt[0]+t*(b[j][0]-pt[0]),y,pt[2]+t*(b[j][2]-pt[2])]));
    }
    if(v>=end)break;
  }
  // Separate analytic section samples catch local depressions between stations.
  // Order outermost, socket, root and midspan cuts first to stop poor fits early.
  const n=Math.ceil(end/8);
  for(let i=0;i<=n;i++){
    const y=i*end/n;
    add(y,sectionWing(p,y,192));
  }
  const priority=y=>Math.min(end-y,Math.abs(y-p.station),Math.abs(y-p.blend),y);
  rows.sort((a,b)=>priority(a.y)-priority(b.y) || b.y-a.y);
  function signedGap(x,z,e) {
    let inside=false,best=Infinity;
    for(let k=0;k<e.length;k+=5) {
      const u=x-e[k],v=z-e[k+1],dx=e[k+2],dz=e[k+3];
      if((v<0)!==(v<dz) && u<v*dx/dz) inside=!inside;
      const t=Math.min(1,Math.max(0,(u*dx+v*dz)*e[k+4]));
      const a=u-t*dx,b=v-t*dz;
      best=Math.min(best,a*a+b*b);
    }
    return (inside?1:-1)*Math.sqrt(best);
  }
  // Parallel or perpendicular to these tubes by construction. Include the
  // second bore allowance where through-tubes also cut the wing. For the
  // payload, a conservative box sweeps down 400 mm for pod removal.
  function evaluate(x,z,r,stop=-Infinity) {
    const R=r+bore;
    let carbon=Infinity,access=Infinity;
    for(const tube of cf) {
      const [a,b]=[tube.a,tube.b];
      const dx=Math.max(0,Math.min(a[0],b[0])-x,x-Math.max(a[0],b[0]));
      const dy=Math.max(0,Math.min(a[1],b[1])-end,-end-Math.max(a[1],b[1]));
      const dz=Math.max(0,Math.min(a[2],b[2])-z,z-Math.max(a[2],b[2]));
      carbon=Math.min(carbon,Math.sqrt(dx*dx+dy*dy+dz*dz)-R-tube.r-(a[0]===b[0]?0:bore));
    }
    for(const o of payload){
      const dx=Math.abs(o.c[0]-x)-o.size[0]/2-R;
      const dy=Math.abs(o.c[1])-o.size[1]/2-end;
      const dz=Math.abs(o.c[2]-200-z)-o.size[2]/2-200-R;
      const gap=Math.max(dx,dy,dz)<=0 ? Math.max(dx,dy,dz):
        Math.sqrt(Math.max(0,dx)**2+Math.max(0,dy)**2+Math.max(0,dz)**2);
      access=Math.min(access,gap);
    }
    const roof=z-R-seam;
    // Hard floors plus preferred reserves. A nominal, valid fit is always
    // retained. Otherwise favour 2.5 mm net cover and 1.4 mm clearances.
    let score=Math.min(1,(Math.min(carbon,access)-minGap)/.9,(roof-minCover)/1.7);
    if(score>1-1e-10)score=1;
    if(score<stop)return null;
    let cover=Infinity,station=0;
    for(const row of rows) {
      const gap=signedGap(x,z,row.edges)-R;
      if(gap<cover) {
        cover=gap;station=row.y;
        score=Math.min(score,(cover-minCover)/1.7);
        if(score<stop)return null;
      }
    }
    return {x,z,r,cover,station,carbon,access,roof,score};
  }
  let axes=original.map(a=>evaluate(a.x,a.z,a.r));
  function valid([a,b]){return a.score>=0 && b.score>=0 && b.x-a.x>=minSep}
  // Each spar can move independently within a cross-section, but its x and z
  // stay constant over the entire original length. The two lists couple only
  // through their x separation. A candidate with less reserve can never
  // improve the optimum for a given x. Prefer the least movement on ties.
  function options({x,z,r},lo,hi) {
    const out=[],R=r+bore+minCover;
    const bottom=Math.ceil(2*(z0+R)),top=Math.floor(2*(z1-R));
    const first=Math.ceil(Math.max(x0+R,lo)),last=Math.floor(Math.min(x1-R,hi));
    for(let i=first;i<=last;i++){
      let best=null;
      for(let j=bottom;j<=top;j++) {
        const height=j/2;
        if(best && best.score===1 && Math.abs(height-z)>=Math.abs(best.z-z))continue;
        const q=evaluate(i,height,r,best?best.score:0);
        if(q && (!best || q.score>best.score || Math.abs(q.z-z)<Math.abs(best.z-z)))best=q;
      }
      if(best){
        best.cost=4*(i-x)**2+(best.z-z)**2;
        out.push(best);
      }
    }
    return out;
  }
  if(auto && !valid(axes)){
    // Keep the nominal longitudinal stations if a vertical adjustment alone
    // satisfies both preferred reserves. Otherwise search both axes.
    const vertical=original.map(a=>options(a,a.x,a.x)[0]);
    if(vertical.every(a=>a && a.score===1) && valid(vertical))axes=vertical;
  }
  if(auto && !valid(axes)){
    const left=options(original[0],-Infinity,x1-minSep-original[1].r-bore-minCover);
    if(left.length) {
      const right=options(original[1],left[0].x+minSep,Infinity);
      let high=-1,low=Infinity;
      for(const a of left)for(const b of right){
        if(b.x-a.x<minSep)continue;
        const score=Math.min(a.score,b.score),cost=a.cost+b.cost;
        if(score>high || score===high && cost<low){
          high=score;low=cost;axes=[a,b];
        }
      }
    }
  }
  const ok=valid(axes);
  const changed=ok&&axes.some((a,i)=>a.x!==original[i].x||a.z!==original[i].z);
  const worst=axes[0].cover<=axes[1].cover?axes[0]:axes[1];
  const reason=ok?(changed?'Straight spars repositioned':'Nominal axes retained'):
    (auto?'No feasible pair on the 1 × 0.5 mm grid':'Fixed axes miss a clearance or spacing limit');
  const output={ok,changed,mode:auto?'auto':'fixed',reason,
    separation:axes[1].x-axes[0].x,cover:worst.cover,station:worst.station,
    carbon:Math.min(...axes.map(a=>a.carbon)),access:Math.min(...axes.map(a=>a.access)),
    axes:axes.map(({score,cost,...a})=>a),allowance:bore,minCover,minGap,minSep,
    samples:rows.length};
  if(memo.size>=32)memo.delete(memo.keys().next().value);
  memo.set(key,JSON.stringify(output));
  return apply(output);
}
if(typeof module!=='undefined' && module.exports)module.exports=fitSpars;
