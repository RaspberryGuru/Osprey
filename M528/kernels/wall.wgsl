// common
@group(0) @binding(0) var<storage,read> off:array<u32>;
@group(0) @binding(1) var<storage,read> edge:array<vec4u>;
@group(0) @binding(2) var<storage,read> aux:array<vec4f>;
@group(0) @binding(3) var<storage,read> y:array<f32>;
@group(0) @binding(4) var<storage,read> k:array<f32>;
@group(0) @binding(5) var<storage,read_write> omega:array<f32>;

@compute @workgroup_size(128)
fn main(@builtin(global_invocation_id) gid:vec3u){
    let i=gid.x;
    if i>=arrayLength(&y){return;}
    var w=omega[i];
    if aux[i].w>0.{
        w=length(vec2f(6.*nu/(0.075*y[i]*y[i]),sqrt(k[i])/(0.5477225575*0.41*y[i])));
        omega[i]=w;
    }
    for(var t=off[i];t<off[i+1];t++){
        let e=edge[t];
        if e.w!=0u && e.w!=2u {omega[e.x]=w;}
    }
}
