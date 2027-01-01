// Same triangular factor as pr_direct. Only the final <=48 cell grid is serial.
@group(0) @binding(0) var<storage,read> a:array<f32>;
@group(0) @binding(1) var<storage,read> b:array<f32>;
@group(0) @binding(2) var<storage,read_write> x:array<f32>;
@compute @workgroup_size(128)
fn main(@builtin(global_invocation_id) gid:vec3u){
 if gid.x!=0u{return;}
 let n=arrayLength(&x);
 for(var i=0u;i<n;i++){ x[i]=b[i]; }
 for(var i=0u;i<n;i++){
   let v=x[i];
   for(var j=i+1u;j<n;j++){x[j]+=a[i*n+j]*v;}
   x[i]=v*a[i*n+i];
 }
 for(var s=0u;s<n;s++){
   let i=n-1u-s;
   var v=x[i];
   for(var j=i+1u;j<n;j++){v+=a[i*n+j]*x[j];}
   x[i]=v;
 }
}
