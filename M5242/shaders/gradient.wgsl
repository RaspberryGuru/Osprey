// Match M5.23 fv_gradient, including the boundary ghost samples and cell limiter.
struct Face { areaWeight: vec4f, centre: vec4f }
@group(0) @binding(0) var<storage,read> off: array<u32>;
@group(0) @binding(1) var<storage,read> edge: array<vec2u>;
@group(0) @binding(2) var<storage,read> faces: array<Face>;
@group(0) @binding(3) var<storage,read> cells: array<vec4f>;
@group(0) @binding(4) var<storage,read> x: array<f32>;
@group(0) @binding(5) var<storage,read_write> y: array<vec4f>;
@compute @workgroup_size(128)
fn main(@builtin(global_invocation_id) gid: vec3u) {
    let i = gid.x;
    if i >= arrayLength(&cells) { return; }
    var g = vec3f(0);
    var lo = 0.0;
    var hi = 0.0;
    for (var k = off[i]; k < off[i+1]; k++) {
        let e = edge[k];
        let f = faces[e.y >> 1u].areaWeight;
        let d = x[e.x]-x[i];
        lo = min(lo,d);
        hi = max(hi,d);
        g += (d * select(1.0-f.w,-f.w,(e.y & 1u)==1u)) * f.xyz;
    }
    g *= 1.0/cells[i].w;
    var r = 1.0;
    for (var k = off[i]; k < off[i+1]; k++) {
        let delta = dot(faces[edge[k].y >> 1u].centre.xyz-cells[i].xyz,g);
        if delta > hi { r = min(r,hi/delta); }
        else if delta < lo { r = min(r,lo/delta); }
    }
    y[i] = vec4f(g*r,0);
}
