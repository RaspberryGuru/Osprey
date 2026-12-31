@group(0) @binding(0) var<storage,read> a: array<f32>;
@group(0) @binding(1) var<storage,read> b: array<f32>;
@group(0) @binding(2) var<storage,read_write> y: array<f32>;
@compute @workgroup_size(128)
fn main(@builtin(global_invocation_id) gid: vec3u) {
    let i = gid.x;
    if i < arrayLength(&y) { y[i] = a[i] + 0.5*b[i]; }
}
