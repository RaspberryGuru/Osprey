// common
@group(0) @binding(0) var<storage,read> links:array<vec4u>;
@group(0) @binding(1) var<storage,read> face:array<Face>;
@group(0) @binding(2) var<storage,read> y:array<f32>;
@group(0) @binding(3) var<storage,read> u:array<f32>;
@group(0) @binding(4) var<storage,read> gu:array<f32>;
@group(0) @binding(5) var<storage,read_write> k:array<f32>;
@group(0) @binding(6) var<storage,read_write> omega:array<f32>;
@group(0) @binding(7) var<storage,read_write> nut:array<f32>;

fn gu3(i:u32)->vec3f{return vec3f(gu[3*i],gu[3*i+1],gu[3*i+2]);}

fn u3(i:u32)->vec3f{return vec3f(u[3*i],u[3*i+1],u[3*i+2]);}

@compute @workgroup_size(128)
fn main(@builtin(global_invocation_id) gid:vec3u){
    let i=gid.x;
    let nb=arrayLength(&k)-arrayLength(&y);
    if i>=nb{return;}
    let f=i+arrayLength(&links)-nb;
    let a=links[f].x;let b=links[f].y;let tag=links[f].z;
    if tag!=2u{k[b]=k[a];omega[b]=omega[a];}
    if tag==2u || tag==3u{
        let v=face[f].s.xyz/face[f].s.w;
        let sn=select(vec3f(0.),(u3(b)-u3(a))*face[f].delta.x,tag==2u);
        var g:array<vec3f,3>;
        for(var j=0u;j<3u;j++){
            let r=gu3(3*a+j);g[j]=r+v*(sn[j]-dot(r,v));
        }
        let s=sqrt(strain2(g[0],g[1],g[2]));
        nut[b]=0.31*k[b]/max(0.31*omega[b],f2(k[b],omega[b],y[a])*s);
    }else if tag==4u{
        let yp=0.5477225575*y[a]*sqrt(k[a])/nu;
        nut[b]=0.;
        if yp>11.530107{nut[b]=nu*(yp*0.41/log(9.8*yp)-1.);}
    }else{nut[b]=nut[a];}
}
