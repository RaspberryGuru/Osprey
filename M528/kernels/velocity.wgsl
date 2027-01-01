// common
@group(0) @binding(0) var<storage,read> off:array<u32>;
@group(0) @binding(1) var<storage,read> edge:array<vec4u>;
@group(0) @binding(2) var<storage,read> h:array<vec4f>;
@group(0) @binding(3) var<storage,read> gp:array<f32>;
@group(0) @binding(4) var<storage,read_write> u:array<f32>;

fn gp3(i:u32)->vec3f{return vec3f(gp[3*i],gp[3*i+1],gp[3*i+2]);}

@compute @workgroup_size(128)
fn main(@builtin(global_invocation_id) gid:vec3u){
    let i=gid.x;
    if i>=arrayLength(&h){return;}
    let v=h[i].xyz-h[i].w*gp3(i);
    for(var j=0u;j<3u;j++){u[3*i+j]=v[j];}
    for(var t=off[i];t<off[i+1];t++){
        let e=edge[t];
        if e.w!=0u && e.w!=2u{
            for(var j=0u;j<3u;j++){
                u[3*e.x+j]=select(v[j],0.,e.w==4u || (e.w==1u && j==1u));
            }
        }
    }
}
