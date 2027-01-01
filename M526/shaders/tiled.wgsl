@group(0) @binding(0) var<storage,read> a: array<f32>;
@group(0) @binding(1) var<storage,read> b: array<f32>;
@group(0) @binding(2) var<storage,read_write> out: array<f32>;
var<workgroup> sums: array<f32,128>;
@compute @workgroup_size(128)
fn main(@builtin(global_invocation_id) gid: vec3u, @builtin(local_invocation_index) k:u32,
        @builtin(workgroup_id) block: vec3u) {
    var v = 0.0;
    // Stride by a whole workgroup. Adjacent lanes read consecutive elements.
    let base = block.x*1024u+k;
    for (var j = 0u; j < 8u; j++) {
        let i = base+j*128u;
        if i < arrayLength(&a) { v += a[i]*b[i]; }
    }
    sums[k] = v;
    for (var stride = 64u; stride > 0u; stride >>= 1u) {
        workgroupBarrier();
        if k < stride { sums[k] += sums[k+stride]; }
    }
    if k == 0u { out[block.x] = sums[0]; }
}
