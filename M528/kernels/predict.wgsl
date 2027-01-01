// common
@group(0) @binding(0) var<storage,read> off:array<u32>;
@group(0) @binding(1) var<storage,read> edge:array<vec4u>;
@group(0) @binding(2) var<storage,read> flow:array<vec4f>;
@group(0) @binding(3) var<storage,read> u:array<f32>;
@group(0) @binding(4) var<storage,read> gp:array<f32>;
@group(0) @binding(5) var<storage,read> eq:array<Equation>;
@group(0) @binding(6) var<storage,read> cell:array<vec4f>;
@group(0) @binding(7) var<storage,read_write> h:array<vec4f>;

fn u3(i:u32)->vec3f{return vec3f(u[3*i],u[3*i+1],u[3*i+2]);}

fn gp3(i:u32)->vec3f{return vec3f(gp[3*i],gp[3*i+1],gp[3*i+2]);}

@compute @workgroup_size(128)
fn main(@builtin(global_invocation_id) gid:vec3u){
    let i=gid.x;
    if i>=arrayLength(&cell){return;}
    let v=cell[i].w;let r=eq[i].diag.w;
    var val=eq[i].rhs.xyz+v*gp3(i)+(vec3f(v/r)-eq[i].diag.xyz)*u3(i);
    for(var t=off[i];t<off[i+1];t++){
        let e=edge[t];
        if e.w==0u{val+=flow[e.y][2u+e.z]*u3(e.x);}
    }
    h[i]=vec4f(val*(r/v),r);
}
