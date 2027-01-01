// A face appears in two rows. Upload its coefficient just once.
@group(0) @binding(0) var<storage,read> face:array<u32>;
@group(0) @binding(1) var<storage,read> upper:array<f32>;
@group(0) @binding(2) var<storage,read_write> w:array<f32>;
@compute @workgroup_size(128)
fn main(@builtin(global_invocation_id) gid:vec3u){
 let i=gid.x;
 if i<arrayLength(&face){w[i]=upper[face[i]];}
}
