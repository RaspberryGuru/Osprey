// Damped Jacobi from zero, then gather P^T (r - A omega D^-1 r).
// Each coarse row owns its sum. No float atomics or cross-workgroup barriers.
@group(0) @binding(0) var<storage,read> off:array<u32>;
@group(0) @binding(1) var<storage,read> col:array<u32>;
@group(0) @binding(2) var<storage,read> w:array<f32>;
@group(0) @binding(3) var<storage,read> inv:array<f32>;
@group(0) @binding(4) var<storage,read> ranges:array<u32>;
@group(0) @binding(5) var<storage,read> child:array<u32>;
@group(0) @binding(6) var<storage,read> rhs:array<f32>;
@group(0) @binding(7) var<storage,read_write> coarse:array<f32>;
const omega=0.75;
@compute @workgroup_size(128)
fn main(@builtin(global_invocation_id) gid:vec3u){
 let c=gid.x;
 if c>=arrayLength(&coarse) {return;}
 var sum=0.0;
 for(var m=ranges[c];m<ranges[c+1];m++){
   let i=child[m];
   var v=0.0;
   for(var k=off[i];k<off[i+1];k++){
      let j=col[k];
      v+=w[k]*(inv[j]*rhs[j]);
   }
   sum+=(1.0-omega)*rhs[i]+omega*v;
 }
 coarse[c]=sum;
}
