// common
@group(0) @binding(0) var<storage,read> links:array<vec4u>;
@group(0) @binding(1) var<storage,read> face:array<Face>;
@group(0) @binding(2) var<storage,read> y:array<f32>;
@group(0) @binding(3) var<storage,read> k:array<f32>;
@group(0) @binding(4) var<storage,read> omega:array<f32>;
@group(0) @binding(5) var<storage,read> gk:array<f32>;
@group(0) @binding(6) var<storage,read> gw:array<f32>;
@group(0) @binding(7) var<storage,read_write> blend:array<vec2f>;

fn gk3(i:u32)->vec3f{return vec3f(gk[3*i],gk[3*i+1],gk[3*i+2]);}

fn gw3(i:u32)->vec3f{return vec3f(gw[3*i],gw[3*i+1],gw[3*i+2]);}

@compute @workgroup_size(128)
fn main(@builtin(global_invocation_id) gid:vec3u){
    let i=gid.x;
    if i>=arrayLength(&blend)-arrayLength(&y){return;}
    let f=i+arrayLength(&links)-(arrayLength(&blend)-arrayLength(&y));
    let l=links[f];
    if l.z==2u{
        let a=l.x;let b=l.y;let v=face[f].s.xyz/face[f].s.w;
        let d=face[f].delta.x;
        let cd=1.712*(dot(gk3(a),gw3(a))-dot(v,gk3(a))*dot(v,gw3(a))+
            (k[b]-k[a])*(omega[b]-omega[a])*d*d)/omega[b];
        blend[b]=vec2f(f1(k[b],omega[b],y[a],cd),cd);
    }
}
