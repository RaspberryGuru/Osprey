// common
@group(0) @binding(0) var<storage,read> off:array<u32>;
@group(0) @binding(1) var<storage,read> edge:array<u32>;
@group(0) @binding(2) var<storage,read> flow:array<vec4f>;
@group(0) @binding(3) var<storage,read> tau:array<vec4f>;
@group(0) @binding(4) var<storage,read> q:array<f32>;
@group(0) @binding(5) var<storage,read_write> eq:array<Equation>;

@compute @workgroup_size(128)
fn main(@builtin(global_invocation_id) gid:vec3u){
    let i=gid.x;
    if i>=arrayLength(&eq){return;}
    var d=eq[i].diag.x;var b=eq[i].rhs.x;var internal=0.;
    for(var t=off[i];t<off[i+1];t++){
        let e=edge[t];let f=e>>2u;let reverse=e&1u;let c=flow[f][2u+reverse];
        if (e&2u)==0u{internal+=c;}
        d+=c;b+=select(1.,-1.,reverse==1u)*tau[f].x;
    }
    let r=max(abs(d),internal)/0.6;
    eq[i].diag.x=r;eq[i].rhs.x=b+(r-d)*q[i];
}
