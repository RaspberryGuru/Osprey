// One diagonally preconditioned CG step. No host scalar round trip.
@group(0) @binding(0) var<storage,read> d: array<f32>;
@group(0) @binding(1) var<storage,read> ad: array<f32>;
@group(0) @binding(2) var<storage,read> inv: array<f32>;
@group(0) @binding(3) var<storage,read> rho: array<f32>;
@group(0) @binding(4) var<storage,read> denom: array<f32>;
@group(0) @binding(5) var<storage,read_write> x: array<f32>;
@group(0) @binding(6) var<storage,read_write> r: array<f32>;
@group(0) @binding(7) var<storage,read_write> z: array<f32>;
@compute @workgroup_size(128)
fn main(@builtin(global_invocation_id) gid: vec3u) {
    let i = gid.x;
    if i >= arrayLength(&x) || denom[0] <= 0.0 { return; }
    let alpha = rho[0]/denom[0];
    x[i] += alpha*d[i];
    r[i] -= alpha*ad[i];
    z[i] = r[i]*inv[i];
}
