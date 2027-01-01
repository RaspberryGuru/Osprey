// common
@group(0) @binding(0) var<storage,read> cell:array<vec4f>;
@group(0) @binding(1) var<storage,read> y:array<f32>;
@group(0) @binding(2) var<storage,read> k:array<f32>;
@group(0) @binding(3) var<storage,read> omega:array<f32>;
@group(0) @binding(4) var<storage,read> aux:array<vec4f>;
@group(0) @binding(5) var<storage,read> mass:array<f32>;
@group(0) @binding(6) var<storage,read> blend:array<vec2f>;
@group(0) @binding(7) var<storage,read_write> eq:array<Equation>;

@compute @workgroup_size(128)
fn main(@builtin(global_invocation_id) gid:vec3u){
    let i=gid.x;
    if i>=arrayLength(&cell){return;}
    let vol=cell[i].w;let w=omega[i];let f=blend[i].x;
    let gamma=0.44+(5./9.-0.44)*f;
    let beta=0.0828-0.0078*f;
    let cap=(0.9/0.31)*w*max(0.31*w,f2(k[i],w,y[i])*aux[i].x);
    let source=gamma*min(aux[i].y,cap);
    let a=(2./3.)*gamma*mass[i];
    let b=(f-1.)*blend[i].y*vol/w;
    eq[i].diag=vec4f(beta*w*vol+max(a,0.)+max(b,0.),0.,0.,aux[i].w);
    eq[i].rhs=vec4f(source*vol-w*(min(a,0.)+min(b,0.)),0.,0.,0.);
}
