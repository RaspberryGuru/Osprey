// common
@group(0) @binding(0) var<storage,read> cell:array<vec4f>;
@group(0) @binding(1) var<storage,read> k:array<f32>;
@group(0) @binding(2) var<storage,read> omega:array<f32>;
@group(0) @binding(3) var<storage,read> aux:array<vec4f>;
@group(0) @binding(4) var<storage,read> mass:array<f32>;
@group(0) @binding(5) var<storage,read> y:array<f32>;
@group(0) @binding(6) var<storage,read_write> eq:array<Equation>;

@compute @workgroup_size(128)
fn main(@builtin(global_invocation_id) gid:vec3u){
    let i=gid.x;
    if i>=arrayLength(&cell){return;}
    let prod=select(aux[i].z,aux[i].z/y[i],aux[i].w>0.);
    let pk=min(prod,0.9*k[i]*omega[i]);
    let a=(2./3.)*mass[i];
    eq[i].diag=vec4f(0.09*omega[i]*cell[i].w+max(a,0.),0.,0.,0.);
    eq[i].rhs=vec4f(pk*cell[i].w-min(a,0.)*k[i],0.,0.,0.);
}
