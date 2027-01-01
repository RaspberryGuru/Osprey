// Sparse child view. A negative lookup indexes the immutable parent.
// Only the validation pass needs a clean reference, or a counter.
@group(0) @binding(0) var<storage,read> parent:array<u32>;
@group(0) @binding(1) var<storage,read> change:array<u32>;
@group(0) @binding(2) var<storage,read> slot:array<i32>;
@group(0) @binding(3) var<storage,read> reference:array<u32>;
@group(0) @binding(4) var<storage,read_write> errors:atomic<u32>;
fn child(i:u32)->u32 {
    let s=slot[i>>9u];
    if s<0 {return parent[u32(-s-1)*512u+(i&511u)];}
    return change[u32(s)*512u+(i&511u)];
}
@compute @workgroup_size(128)
fn main(@builtin(global_invocation_id) gid:vec3u){
    let i=gid.x;
    if i<arrayLength(&reference) && child(i)!=reference[i] {atomicAdd(&errors,1u);}
}
