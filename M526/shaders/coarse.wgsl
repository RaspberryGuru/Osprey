@group(0) @binding(0) var<storage,read> inverse:array<f32>;
@group(0) @binding(1) var<storage,read> b:array<f32>;
@group(0) @binding(2) var<storage,read_write> x:array<f32>;
@compute @workgroup_size(128)
fn main(@builtin(global_invocation_id) gid:vec3u){
 let i=gid.x;
 let n=arrayLength(&x);
 if i>=n{return;}
 var s=0.0;
 for(var j=0u;j<n;j++){s+=inverse[i*n+j]*b[j];}
 x[i]=s;
}
