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
        let d=eq[i].diag[j];
        let x=q[dim*i+j];
        let raw=abs(v-d*x);
        var value=raw;
        if mask[4]!=0u {
            // Same quotient as sweep.wgsl. A fused v-d*x can be nonzero
            // even at a representable fixed point of the FP32 iteration.
            let proposal=v/d;
            // Compare stored FP32 bits before allowing a multiply-subtract
            // contraction to introduce a spurious sub-ULP correction.
            let same=bitcast<u32>(proposal)==bitcast<u32>(x);
            let correction=select(abs(d)*abs(proposal-x),0.,same);
            let slack=(3.*1.1920928955078125e-7)*abs(v);
            value=max(correction,max(0.,raw-slack));
            if !(d>0. && d<3.4e38 && correction<3.4e38) {
                value=3.4e38;
            }
        }
        res[i][j]=value;
    }
}
