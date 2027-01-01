@group(0) @binding(0) var<storage,read> b:array<f32>;
@group(0) @binding(1) var<storage,read_write> ax:array<f32>;
@compute @workgroup_size(128)
fn main(@builtin(global_invocation_id) gid:vec3u){
 if gid.x<arrayLength(&ax){ax[gid.x]=abs(b[gid.x]-ax[gid.x]);}
}
