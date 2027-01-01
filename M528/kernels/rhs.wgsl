// common
@group(0) @binding(0) var<storage,read> off:array<u32>;
@group(0) @binding(1) var<storage,read> edge:array<vec4u>;
@group(0) @binding(2) var<storage,read> flow:array<vec4f>;
@group(0) @binding(3) var<storage,read> p:array<f32>;
@group(0) @binding(4) var<storage,read_write> x:array<f32>;
@group(0) @binding(5) var<storage,read_write> ground:array<f32>;
@group(0) @binding(6) var<storage,read_write> rhs:array<f32>;

@compute @workgroup_size(128)
fn main(@builtin(global_invocation_id) gid:vec3u){
    let i=gid.x;
    if i>=arrayLength(&x){return;}
    var b=0.;var g=0.;
    for(var t=off[i];t<off[i+1];t++){
        let e=edge[t];let a=flow[e.y];
        b+=select(-a.x,a.x,e.z==1u);
        if e.w==3u{g+=a.y;}
    }
    x[i]=p[i];ground[i]=g;rhs[i]=b;
}
