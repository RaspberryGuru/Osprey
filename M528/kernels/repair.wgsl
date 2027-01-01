// common
@group(0) @binding(0) var<storage,read> off:array<u32>;
@group(0) @binding(1) var<storage,read> edge:array<vec4u>;
@group(0) @binding(2) var<storage,read> face:array<Face>;
@group(0) @binding(3) var<storage,read> q:array<f32>;
@group(0) @binding(4) var<storage,read_write> tmp:array<f32>;

@compute @workgroup_size(128)
fn main(@builtin(global_invocation_id) gid:vec3u){
    let i=gid.x;
    if i>=arrayLength(&tmp){return;}
    var v=q[i];
    if v<=0.{
        var num=0.;var den=0.;
        for(var t=off[i];t<off[i+1];t++){
            let e=edge[t];let a=face[e.y].s.w;
            let w=face[e.y].center.w;
            var x=1e-15;
            if e.w==0u{x+=select(1.-w,w,e.z==1u)*(max(q[e.x],1e-15)-1e-15);}
            if e.w==2u{x=q[e.x];}
            num+=a*x;den+=a;
        }
        v=num/den;
    }
    tmp[i]=max(v,1e-15);
}
