// Millimetres. Positive fluid. Narrow-band implicit samples, not a redistanced field.
struct Part {
  lo:vec4f, hi:vec4f, a:vec4f, b:vec4f, c:vec4f, d:vec4f, e:vec4f
}
@group(0) @binding(0) var<storage, read> parts:array<Part>;
@group(0) @binding(1) var<storage, read> rings:array<vec4f>;
@group(0) @binding(2) var<storage, read> tiles:array<vec4f>;
@group(0) @binding(3) var<storage, read_write> samples:array<f32>;

fn box(x:vec3f) -> f32 {
    return length(max(x,vec3f(0.0))) + min(max(x.x,max(x.y,x.z)),0.0);
}
fn cap(x:vec2f) -> f32 {
    return length(max(x,vec2f(0.0))) + min(max(x.x,x.y),0.0);
}
// Cross-section polygon at the query station. Interpolate corresponding loft points.
fn loft(p:vec3f,s:Part) -> f32 {
    let q=select(p,p.yxz,s.a.x>0.5);
    let k=u32(s.a.y);
    let count=u32(s.a.z);
    let last=k+(u32(s.a.w)-1u)*count;
    var j=k;
    while j+count<last && rings[j+count].x<q.x { j+=count; }
    let t=clamp((q.x-rings[j].x)/(rings[j+count].x-rings[j].x),0.0,1.0);
    var a=mix(rings[j+count-1u].yz,rings[j+2u*count-1u].yz,t);
    var sq=1e12;
    var inside=false;
    for (var i=j;i<j+count;i++) {
        let b=mix(rings[i].yz,rings[i+count].yz,t);
        let v=b-a;
        let w=q.yz-a;
        let diff=w-v*clamp(dot(v,w)/max(dot(v,v),1e-20),0.0,1.0);
        sq=min(sq,dot(diff,diff));
        if ((a.y>q.z)!=(b.y>q.z)) {
            if ((w.x*v.y < w.y*v.x)==(v.y>0.0)) { inside=!inside; }
        }
        a=b;
    }
    let front=select(rings[k].x-q.x,-1e6,s.a.x>0.5);
    return cap(vec2f(select(1.0,-1.0,inside)*sqrt(sq),max(front,q.x-rings[last].x)));
}
fn primitive(p:vec3f,s:Part)->f32 {
    if s.lo.w==1.0 {
        let u=p-s.a.xyz;
        return box(abs(vec3f(dot(u,s.c.xyz),dot(u,s.d.xyz),dot(u,s.e.xyz)))-s.b.xyz+s.a.w)-s.a.w;
    }
    if s.lo.w==2.0 {
        let u=p-s.a.xyz;
        let t=dot(u,s.b.xyz);
        return cap(vec2f(length(u-s.b.xyz*t)-s.a.w,abs(t)-s.b.w));
    }
    if s.lo.w==3.0 {
        let u=p-s.a.xyz;
        let t=clamp(dot(u,s.b.xyz),0.0,s.b.w);
        let v=u-s.b.xyz*t;
        return length(v*vec3f(1.0,s.c.x,1.0))-s.a.w;
    }
    return loft(p,s);
}
@compute @workgroup_size(128)
fn main(@builtin(global_invocation_id) gid:vec3u) {
    let i=gid.x;
    if i>=arrayLength(&tiles)*512u { return; }
    let tile=tiles[i>>9u];
    let p=tile.xyz+tile.w*vec3f(f32((i>>6u)&7u),f32((i>>3u)&7u),f32(i&7u));
    let band=1.5*tile.w;
    var h=band;
    for (var j=0u;j<arrayLength(&parts);j++){
        let s=parts[j];
        if any(p<s.lo.xyz-band)||any(p>s.hi.xyz+band) {continue;}
        let v=primitive(p,s);
        if s.hi.w<0.0 { h=max(h,-v); } else { h=min(h,v); }
    }
    samples[i]=max(-band,h);
}
