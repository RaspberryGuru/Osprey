// common
@group(0) @binding(0) var<storage,read> ax:array<f32>;
@group(0) @binding(1) var<storage,read> rhs:array<f32>;
@group(0) @binding(2) var<storage,read> ground:array<f32>;
@group(0) @binding(3) var<storage,read> total:array<f32>;
@group(0) @binding(4) var<storage,read_write> r:array<f32>;
@group(0) @binding(5) var<storage,read_write> scale:array<f32>;
@group(0) @binding(6) var<storage,read_write> err:array<f32>;

@compute @workgroup_size(128)
fn main(@builtin(global_invocation_id) gid:vec3u){
    let i=gid.x;
    if i>=arrayLength(&r){return;}
    let v=ground[i]*(total[0]/f32(arrayLength(&r)));
    scale[i]=abs(ax[i]-v)+abs(rhs[i]-v);
    r[i]=rhs[i]-ax[i];err[i]=abs(r[i]);
}
