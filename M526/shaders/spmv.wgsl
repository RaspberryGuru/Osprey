// Directed CSR. The ground term is small and must survive cancellation.
@group(0) @binding(0) var<storage,read> off: array<u32>;
@group(0) @binding(1) var<storage,read> col: array<u32>;
@group(0) @binding(2) var<storage,read> w: array<f32>;
@group(0) @binding(3) var<storage,read> ground: array<f32>;
@group(0) @binding(4) var<storage,read> p: array<f32>;
@group(0) @binding(5) var<storage,read_write> y: array<f32>;
@compute @workgroup_size(128)
fn main(@builtin(global_invocation_id) gid: vec3u) {
    let i = gid.x;
    if i >= arrayLength(&y) { return; }
    var value = ground[i]*p[i];
    for (var k = off[i]; k < off[i+1]; k++) {
        value += w[k]*(p[i]-p[col[k]]);
    }
    y[i] = value;
}
