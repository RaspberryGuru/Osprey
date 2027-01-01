// common
@group(0) @binding(0) var<storage,read> off:array<u32>;
@group(0) @binding(1) var<storage,read> child:array<u32>;
@group(0) @binding(2) var<storage,read> fine:array<f32>;
@group(0) @binding(3) var<storage,read_write> coarse:array<f32>;

@compute @workgroup_size(128)
fn main(@builtin(global_invocation_id) gid:vec3u){
    let i=gid.x;
    if i>=arrayLength(&coarse){return;}
    var s=0.;
    for(var j=off[i];j<off[i+1];j++){s+=fine[child[j]];}
    coarse[i]=s;
}
