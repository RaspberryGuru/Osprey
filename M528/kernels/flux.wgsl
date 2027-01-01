// common
@group(0) @binding(0) var<storage,read> links:array<vec4u>;
@group(0) @binding(1) var<storage,read> x:array<f32>;
@group(0) @binding(2) var<storage,read_write> flow:array<vec4f>;

@compute @workgroup_size(128)
fn main(@builtin(global_invocation_id) gid:vec3u){
    let i=gid.x;
    if i>=arrayLength(&links){return;}
    let e=links[i];
    var dp=x[e.x];
    if e.z==0u{dp-=x[e.y];}
    flow[i].x+=flow[i].y*dp;
}
