// common
@group(0) @binding(0) var<storage,read> y:array<f32>;
@group(0) @binding(1) var<storage,read_write> k:array<f32>;
@group(0) @binding(2) var<storage,read> omega:array<f32>;
@group(0) @binding(3) var<storage,read> aux:array<vec4f>;
@group(0) @binding(4) var<storage,read_write> nut:array<f32>;

@group(0) @binding(5) var<storage,read> repaired:array<f32>;
@compute @workgroup_size(128)
fn main(@builtin(global_invocation_id) gid:vec3u){
    let i=gid.x;
    if i>=arrayLength(&y){return;}
    k[i]=repaired[i];
    nut[i]=0.31*k[i]/max(0.31*omega[i],aux[i].x*f2(k[i],omega[i],y[i]));
}
