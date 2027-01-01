// common
@group(0) @binding(0) var<storage,read> links:array<vec4u>;
@group(0) @binding(1) var<storage,read> face:array<Face>;
@group(0) @binding(2) var<storage,read> q:array<f32>;
@group(0) @binding(3) var<storage,read> g:array<f32>;
@group(0) @binding(4) var<storage,read> blend:array<vec2f>;
@group(0) @binding(5) var<storage,read> nut:array<f32>;
@group(0) @binding(6) var<storage,read_write> flow:array<vec4f>;
@group(0) @binding(7) var<storage,read_write> tau:array<vec4f>;

fn g3(i:u32)->vec3f{return vec3f(g[3*i],g[3*i+1],g[3*i+2]);}
fn diff(i:u32)->f32{return nu+(0.856-0.356*blend[i].x)*nut[i];}

@compute @workgroup_size(128)
fn main(@builtin(global_invocation_id) gid:vec3u){
    let i=gid.x;
    if i>=arrayLength(&links){return;}
    let a=links[i].x;let b=links[i].y;let tag=links[i].z;
    let d=face[i].delta;let s=face[i].s.w;let phi=flow[i].x;
    var flux=0.;var coef=vec2f(0.);
    if tag==0u{
        let w=face[i].center.w;
        let base=(w*diff(a)+(1.-w)*diff(b))*s;
        coef=base*d.x+max(vec2f(-phi,phi),vec2f(0.));
        let lim=d.x*abs(q[b]-q[a]);
        let corr=dot(d.yzw,w*g3(a)+(1.-w)*g3(b));
        flux=base*clamp(corr,-lim,lim);
    }else if tag==2u{
        coef.x=diff(b)*s*d.x-phi;flux=coef.x*q[b];
    }
    flow[i]=vec4f(phi,0.,coef);tau[i].x=flux;
}
