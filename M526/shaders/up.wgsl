// Reconstruct x_pre + P x_coarse on demand. Apply adjoint Jacobi.
@group(0) @binding(0) var<storage,read> off:array<u32>;
@group(0) @binding(1) var<storage,read> col:array<u32>;
@group(0) @binding(2) var<storage,read> w:array<f32>;
@group(0) @binding(3) var<storage,read> inv:array<f32>;
@group(0) @binding(4) var<storage,read> parent:array<u32>;
@group(0) @binding(5) var<storage,read> rhs:array<f32>;
@group(0) @binding(6) var<storage,read> coarse:array<f32>;
@group(0) @binding(7) var<storage,read_write> out:array<f32>;
const omega=0.75;
fn correction(i:u32)->f32 {return omega*inv[i]*rhs[i]+coarse[parent[i]];}
@compute @workgroup_size(128)
fn main(@builtin(global_invocation_id) gid:vec3u){
 let i=gid.x;
 if i>=arrayLength(&out){return;}
 var v=rhs[i];
 for(var k=off[i];k<off[i+1];k++){v+=w[k]*correction(col[k]);}
 out[i]=(1.0-omega)*correction(i)+omega*inv[i]*v;
}
