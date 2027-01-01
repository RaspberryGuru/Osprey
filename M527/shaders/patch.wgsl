@group(0) @binding(0) var<storage,read> edits: array<vec2u>;
@group(0) @binding(1) var<storage,read_write> p: array<f32>;
@compute @workgroup_size(128)
fn main(@builtin(global_invocation_id) gid: vec3u) {
    if gid.x < arrayLength(&edits) {
        let pair=edits[gid.x];
        p[pair.x]=bitcast<f32>(pair.y);
    }
}
