// common
@group(0) @binding(0) var<storage,read> links:array<vec4u>;
@group(0) @binding(1) var<storage,read> face:array<Face>;
@group(0) @binding(2) var<storage,read> u:array<f32>;
@group(0) @binding(3) var<storage,read> h:array<vec4f>;
@group(0) @binding(4) var<storage,read> p:array<f32>;
@group(0) @binding(5) var<storage,read> gp:array<f32>;
@group(0) @binding(6) var<storage,read_write> flow:array<vec4f>;
@group(0) @binding(7) var<storage,read_write> upper:array<f32>;

fn u3(i:u32)->vec3f{return vec3f(u[3*i],u[3*i+1],u[3*i+2]);}

fn gp3(i:u32)->vec3f{return vec3f(gp[3*i],gp[3*i+1],gp[3*i+2]);}

@compute @workgroup_size(128)
fn main(@builtin(global_invocation_id) gid:vec3u){
    let i=gid.x;
    if i>=arrayLength(&links){return;}
    let link=links[i];let a=link.x;let b=link.y;
    let s=face[i].s;let dx=face[i].delta;
    var c=0.;var flux=0.;
    if link.z==0u{
        let w=face[i].center.w;let z=1.-w;
        let hh=w*h[a]+z*h[b];let v=hh.w*s.w;c=v*dx.x;
        let corr=dot(dx.yzw,w*gp3(a)+z*gp3(b));
        let bound=abs(p[b]-p[a])*dx.x;
        flux=dot(s.xyz,hh.xyz)-v*clamp(corr,-bound,bound);
        upper[i]=c;
    }else if link.z==3u{
        flux=dot(s.xyz,h[a].xyz);c=h[a].w*s.w*dx.x;
    }else if link.z==2u{flux=dot(s.xyz,u3(b));}
    flow[i]=vec4f(flux,c,0.,0.);
}
