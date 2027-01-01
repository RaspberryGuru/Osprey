// common
@group(0) @binding(0) var<storage,read> off:array<u32>;
@group(0) @binding(1) var<storage,read> weight:array<f32>;
@group(0) @binding(2) var<storage,read> ground:array<f32>;
@group(0) @binding(3) var<storage,read_write> inv:array<f32>;

@compute @workgroup_size(128)
fn main(@builtin(global_invocation_id) gid:vec3u){
    let i=gid.x;
    if i>=arrayLength(&inv){return;}
    var s=ground[i];
    for(var j=off[i];j<off[i+1];j++){s+=weight[j];}
    inv[i]=1./s;
}
