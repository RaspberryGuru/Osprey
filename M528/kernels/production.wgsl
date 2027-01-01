// common
@group(0) @binding(0) var<storage,read> off:array<u32>;
@group(0) @binding(1) var<storage,read> edge:array<vec4u>;
@group(0) @binding(2) var<storage,read> face:array<Face>;
@group(0) @binding(3) var<storage,read> u:array<f32>;
@group(0) @binding(4) var<storage,read> gu:array<f32>;
@group(0) @binding(5) var<storage,read> k:array<f32>;
@group(0) @binding(6) var<storage,read> nut:array<f32>;
@group(0) @binding(7) var<storage,read_write> aux:array<vec4f>;

fn gu3(i:u32)->vec3f{return vec3f(gu[3*i],gu[3*i+1],gu[3*i+2]);}

fn u3(i:u32)->vec3f{return vec3f(u[3*i],u[3*i+1],u[3*i+2]);}

@compute @workgroup_size(128)
fn main(@builtin(global_invocation_id) gid:vec3u){
    let i=gid.x;
    if i>=arrayLength(&aux){return;}
    let a=gu3(3*i);let b=gu3(3*i+1);let c=gu3(3*i+2);
    let s=strain2(a,b,c);let tr=a.x+b.y+c.z;
    let base=s-2./3.*tr*tr;
    var wall=0.;var prod=0.;
    for(var t=off[i];t<off[i+1];t++){
        let e=edge[t];
        if e.w==4u{
            wall+=1.;
            prod+=(nut[e.x]+nu)*face[e.y].delta.x;
        }
    }
    if wall>0.{
        prod=prod/wall*length(u3(i))*0.5477225575*sqrt(k[i])/0.41;
    }else{prod=nut[i]*base;}
    aux[i]=vec4f(sqrt(s),base,prod,wall);
}
