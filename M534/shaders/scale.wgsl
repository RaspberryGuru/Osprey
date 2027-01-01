// Form D^-1 r once per cell before the restriction gather.
@group(0) @binding(0) var<storage,read> inv:array<f32>;
@group(0) @binding(1) var<storage,read> rhs:array<f32>;
@group(0) @binding(2) var<storage,read_write> out:array<f32>;
@compute @workgroup_size(128)
fn main(@builtin(global_invocation_id) gid:vec3u){
 let i=gid.x;
 if i<arrayLength(&out){out[i]=inv[i]*rhs[i];}
}
