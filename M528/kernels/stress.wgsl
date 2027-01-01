// common
@group(0) @binding(0) var<storage,read> links:array<vec4u>;
@group(0) @binding(1) var<storage,read> face:array<Face>;
@group(0) @binding(2) var<storage,read> u:array<f32>;
@group(0) @binding(3) var<storage,read> gu:array<f32>;
@group(0) @binding(4) var<storage,read> nut:array<f32>;
@group(0) @binding(5) var<storage,read_write> flow:array<vec4f>;
@group(0) @binding(6) var<storage,read_write> tau:array<vec4f>;

fn u3(i:u32)->vec3f{return vec3f(u[3*i],u[3*i+1],u[3*i+2]);}

fn gu3(i:u32)->vec3f{return vec3f(gu[3*i],gu[3*i+1],gu[3*i+2]);}

fn trans(i:u32,s:vec3f)->vec3f{
    let a=gu3(3*i);let b=gu3(3*i+1);let c=gu3(3*i+2);
    return a*s.x+b*s.y+c*s.z-(2./3.)*(a.x+b.y+c.z)*s;
}

@compute @workgroup_size(128)
fn main(@builtin(global_invocation_id) gid:vec3u){
    let i=gid.x;
    if i>=arrayLength(&links){return;}
    let link=links[i];let a=link.x;let b=link.y;let tag=link.z;
    let s=face[i].s;let dx=face[i].delta;let phi=flow[i].x;
    let du=(u3(b)-u3(a))*dx.x;
    if tag==0u{
        let w=face[i].center.w;let z=1.-w;
        let diff=(w*nut[a]+z*nut[b]+nu)*s.w;
        let c=diff*dx.x;
        flow[i]=vec4f(phi,0.,c+max(-phi,0.),c+max(phi,0.));
        var corr=vec3f(0.);
        for(var j=0u;j<3u;j++){
            corr[j]=dot(dx.yzw,w*gu3(3*a+j)+z*gu3(3*b+j));
        }
        let cm=dot(corr,corr);let dm=dot(du,du);
        var lim=1.;
        if cm>dm {lim=sqrt(dm/cm);}
        let stress=w*(nu+nut[a])*trans(a,s.xyz)+z*(nu+nut[b])*trans(b,s.xyz);
        tau[i]=vec4f(stress+diff*lim*corr,0.);
    }else{
        let mu=nut[b]+nu;
        let c=mu*dx.x*s.w;
        var g=du;
        var extra=0.;var coeff=0.;
        var visc=trans(a,s.xyz);
        if tag==1u{
            extra=c;
            visc=-(2./3.)*(gu[9*a]+gu[9*a+8])*s.xyz;
        }else{
            if tag!=3u{coeff=c-phi;}
            for(var j=0u;j<3u;j++){g[j]-=dot(gu3(3*a+j),s.xyz)/s.w;}
        }
        flow[i]=vec4f(phi,0.,coeff,0.);
        tau[i]=vec4f(coeff*u3(b)+mu*(visc+dot(g,s.xyz)*s.xyz/(3.*s.w)),extra);
    }
}
