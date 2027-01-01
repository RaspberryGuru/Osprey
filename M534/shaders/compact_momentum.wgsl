// common
@group(0) @binding(0) var<storage,read> off:array<u32>;
@group(0) @binding(1) var<storage,read> edge:array<u32>;
@group(0) @binding(2) var<storage,read> flow:array<vec4f>;
@group(0) @binding(3) var<storage,read> tau:array<vec4f>;
@group(0) @binding(4) var<storage,read> u:array<f32>;
@group(0) @binding(5) var<storage,read> gp:array<f32>;
@group(0) @binding(6) var<storage,read> src:array<vec4f>;
@group(0) @binding(7) var<storage,read_write> eq:array<Equation>;

fn u3(i:u32)->vec3f{return vec3f(u[3*i],u[3*i+1],u[3*i+2]);}

fn gp3(i:u32)->vec3f{return vec3f(gp[3*i],gp[3*i+1],gp[3*i+2]);}

@compute @workgroup_size(128)
fn main(@builtin(global_invocation_id) gid:vec3u){
    let i=gid.x;
    if i>=arrayLength(&eq){return;}
    let vol=src[i].w;
    var b=src[i].xyz;
    var r=0.;var extra=0.;var internal=0.;
    for(var t=off[i];t<off[i+1];t++){
        let e=edge[t];let f=e>>2u;let reverse=e&1u;let c=flow[f][2u+reverse];
        r+=c;
        if (e&2u)==0u {internal+=c;}
        extra+=tau[f].w;
        b+=select(1.,-1.,reverse==1u)*tau[f].xyz;
    }
    let d=max(abs(r+extra),internal)/0.7;
    eq[i].diag=vec4f(d,d+extra,d,vol/(d+extra/3.));
    eq[i].rhs=vec4f(b+(d-r)*u3(i)-gp3(i)*vol,0.);
}
