@group(0) @binding(0) var<storage,read> d:array<f32>;
@group(0) @binding(1) var<storage,read> ad:array<f32>;
@group(0) @binding(2) var<storage,read> rho:array<f32>;
@group(0) @binding(3) var<storage,read> den:array<f32>;
@group(0) @binding(4) var<storage,read_write> x:array<f32>;
@group(0) @binding(5) var<storage,read_write> r:array<f32>;
@group(0) @binding(6) var<storage,read_write> previous:array<f32>;
@group(0) @binding(7) var<storage,read_write> failed:array<u32>;
@compute @workgroup_size(128)
fn main(@builtin(global_invocation_id) gid:vec3u){
 let i=gid.x;
 if i>=arrayLength(&x){return;}
 if !(rho[0]>0.0 && den[0]>0.0 && rho[0]<3.4e38 && den[0]<3.4e38) {
    if i==0u{failed[0]=1u;} return;
 }
 let alpha=rho[0]/den[0];
 x[i]+=alpha*d[i];
 r[i]-=alpha*ad[i];
 if i==0u{previous[0]=rho[0];}
}
