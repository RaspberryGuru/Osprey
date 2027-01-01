// common
@group(0) @binding(0) var<storage,read> off:array<u32>;
@group(0) @binding(1) var<storage,read> edge:array<vec4u>;
@group(0) @binding(2) var<storage,read> x:array<f32>;
@group(0) @binding(3) var<storage,read_write> p:array<f32>;

@compute @workgroup_size(128)
fn main(@builtin(global_invocation_id) gid:vec3u){
    let i=gid.x;
    if i>=arrayLength(&x){return;}
    let v=p[i]+0.3*(x[i]-p[i]);p[i]=v;
    for(var t=off[i];t<off[i+1];t++){
        let e=edge[t];
        if e.w!=0u{p[e.x]=select(v,0.,e.w==3u);}
    }
}
