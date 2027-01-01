@group(0) @binding(0) var<storage,read> norm:array<f32>;
@group(0) @binding(1) var<storage,read> fail:array<u32>;
@group(0) @binding(2) var<storage,read_write> value:array<f32>;
@compute @workgroup_size(128)
fn main(@builtin(global_invocation_id) gid:vec3u){
 if gid.x==0u {value[0]=select(norm[0],-1.0,fail[0]!=0u);}
}
