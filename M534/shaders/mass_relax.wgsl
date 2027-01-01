// common
@group(0) @binding(0) var<storage,read> off:array<u32>;
@group(0) @binding(1) var<storage,read> edge:array<vec4u>;
@group(0) @binding(2) var<storage,read> flow:array<vec4f>;
@group(0) @binding(3) var<storage,read_write> mass:array<f32>;
@group(0) @binding(4) var<storage,read_write> err:array<f32>;

@group(0) @binding(5) var<storage,read> x:array<f32>;
@group(0) @binding(6) var<storage,read_write> p:array<f32>;
@compute @workgroup_size(128)
fn main(@builtin(global_invocation_id) gid:vec3u){
    let i=gid.x;
    if i>=arrayLength(&mass){return;}
    var d=0.;
    let v=p[i]+0.3*(x[i]-p[i]);p[i]=v;
    for(var t=off[i];t<off[i+1];t++){
        let e=edge[t];
        if e.w!=0u{p[e.x]=select(v,0.,e.w==3u);}
        d+=select(1.,-1.,e.z==1u)*flow[e.y].x;
    }
    mass[i]=d;err[i]=abs(d);
}
