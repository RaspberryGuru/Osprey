// common
@group(0) @binding(0) var<storage,read> links:array<vec4u>;
@group(0) @binding(1) var<storage,read> face:array<Face>;
@group(0) @binding(2) var<storage,read> u:array<f32>;
@group(0) @binding(3) var<storage,read> gu:array<f32>;
@group(0) @binding(4) var<storage,read> p:array<f32>;
@group(0) @binding(5) var<storage,read> nut:array<f32>;
@group(0) @binding(6) var<storage,read> reference:array<f32>;
@group(0) @binding(7) var<storage,read_write> out:array<vec4f>;

fn gu3(i:u32)->vec3f{return vec3f(gu[3*i],gu[3*i+1],gu[3*i+2]);}

fn trans(i:u32,s:vec3f)->vec3f{
    let a=gu3(3*i);let b=gu3(3*i+1);let c=gu3(3*i+2);
    return a*s.x+b*s.y+c*s.z-(2./3.)*(a.x+b.y+c.z)*s;
}

fn u3(i:u32)->vec3f{return vec3f(u[3*i],u[3*i+1],u[3*i+2]);}

@compute @workgroup_size(128)
fn main(@builtin(global_invocation_id) gid:vec3u){
    let i=gid.x;
    let nb=arrayLength(&out)/2u;
    if i>=nb{return;}
    let f=i+arrayLength(&links)-nb;let l=links[f];
    var force=vec3f(0.);var visc=vec3f(0.);
    let s=face[f].s;
    let r=face[f].center.xyz-vec3f(reference[0],reference[1],reference[2])*0.001;
    if l.z==4u{
        let a=l.x;let v=u3(a);let d=face[f].delta.x;
        var norm=vec3f(0.);
        for(var j=0u;j<3u;j++){norm[j]=dot(gu3(3*a+j),s.xyz)/s.w;}
        force=s.xyz*p[a];
        visc=(nut[l.y]+nu)*(s.w*d*v-trans(a,s.xyz)-s.xyz*dot(s.xyz,-v*d-norm)/(3.*s.w));
    }
    out[i]=vec4f(force.xz,cross(r,force).y,0.);
    out[i+nb]=vec4f(visc.xz,cross(r,visc).y,0.);
}
