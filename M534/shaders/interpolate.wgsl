// Store the prolongated correction once instead of gathering parents per edge.
@group(0) @binding(0) var<storage,read> inv:array<f32>;
@group(0) @binding(1) var<storage,read> parent:array<u32>;
@group(0) @binding(2) var<storage,read> rhs:array<f32>;
@group(0) @binding(3) var<storage,read> coarse:array<f32>;
@group(0) @binding(4) var<storage,read_write> out:array<f32>;
@compute @workgroup_size(128)
fn main(@builtin(global_invocation_id) gid:vec3u){
 let i=gid.x;
 if i<arrayLength(&out){out[i]=0.75*inv[i]*rhs[i]+coarse[parent[i]];}
}
