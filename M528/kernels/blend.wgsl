// common
@group(0) @binding(0) var<storage,read> y:array<f32>;
@group(0) @binding(1) var<storage,read> k:array<f32>;
@group(0) @binding(2) var<storage,read> omega:array<f32>;
@group(0) @binding(3) var<storage,read> gk:array<f32>;
@group(0) @binding(4) var<storage,read> gw:array<f32>;
@group(0) @binding(5) var<storage,read_write> blend:array<vec2f>;

fn gk3(i:u32)->vec3f{return vec3f(gk[3*i],gk[3*i+1],gk[3*i+2]);}

fn gw3(i:u32)->vec3f{return vec3f(gw[3*i],gw[3*i+1],gw[3*i+2]);}

@compute @workgroup_size(128)
fn main(@builtin(global_invocation_id) gid:vec3u){
    let i=gid.x;
    if i>=arrayLength(&y){return;}
    let cd=1.712*dot(gk3(i),gw3(i))/omega[i];
    blend[i]=vec2f(f1(k[i],omega[i],y[i],cd),cd);
}
