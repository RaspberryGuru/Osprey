@group(0) @binding(0) var<storage,read> b:array<f32>;
@group(0) @binding(1) var<storage,read_write> x:array<f32>;
@group(0) @binding(2) var<storage,read_write> r:array<f32>;
@group(0) @binding(3) var<storage,read_write> d:array<f32>;
@group(0) @binding(4) var<storage,read_write> previous:array<f32>;
@group(0) @binding(5) var<storage,read_write> failed:array<u32>;
@compute @workgroup_size(128)
fn main(@builtin(global_invocation_id) gid:vec3u){
 let i=gid.x;
 if i==0u{previous[0]=0.0;failed[0]=0u;}
 if i<arrayLength(&x){x[i]=0.0;r[i]=b[i];d[i]=0.0;}
}
