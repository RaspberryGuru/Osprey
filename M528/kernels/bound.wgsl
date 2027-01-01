// common
@group(0) @binding(0) var<storage,read> tmp:array<f32>;
@group(0) @binding(1) var<storage,read_write> q:array<f32>;

@compute @workgroup_size(128)
fn main(@builtin(global_invocation_id) gid:vec3u){
    let i=gid.x;
    if i<arrayLength(&tmp){q[i]=tmp[i];}
}
