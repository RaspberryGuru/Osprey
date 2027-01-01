@group(0) @binding(0) var<storage,read> z: array<f32>;
@group(0) @binding(1) var<storage,read> old: array<f32>;
@group(0) @binding(2) var<storage,read> next: array<f32>;
@group(0) @binding(3) var<storage,read_write> d: array<f32>;
@compute @workgroup_size(128)
fn main(@builtin(global_invocation_id) gid: vec3u) {
    let i = gid.x;
    if i < arrayLength(&d) {
        var v=z[i];
        if old[0]>0.0 { v+=(next[0]/old[0])*d[i]; }
        d[i]=v;
    }
}
