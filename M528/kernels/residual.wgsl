// common
@group(0) @binding(0) var<storage,read> off:array<u32>;
@group(0) @binding(1) var<storage,read> edge:array<vec4u>;
@group(0) @binding(2) var<storage,read> flow:array<vec4f>;
@group(0) @binding(3) var<storage,read> eq:array<Equation>;
@group(0) @binding(4) var<storage,read> mask:array<u32>;
@group(0) @binding(5) var<storage,read> q:array<f32>;
@group(0) @binding(6) var<storage,read_write> res:array<vec4f>;

@compute @workgroup_size(128)
fn main(@builtin(global_invocation_id) gid:vec3u){
    let t=gid.x;
    if t>=arrayLength(&eq){return;}
    let i=t;res[i]=vec4f(0.);

    let dim=mask[3];
    if dim==1u && eq[i].diag.w>0.{return;}
    var a=vec3f(0.);
    for(var r=off[i];r<off[i+1];r++){
        let e=edge[r];
        if e.w==0u{
            let c=flow[e.y][2u+e.z];
            for(var j=0u;j<dim;j++){a[j]+=c*q[dim*e.x+j];}
        }
    }
    for(var j=0u;j<dim;j++){
        let v=a[j]+eq[i].rhs[j];
        res[i][j]=abs(v-eq[i].diag[j]*q[dim*i+j]);
    }
}
