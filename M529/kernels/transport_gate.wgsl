// Gate only the common prefix. The live M5.28 correction test begins after sweep 3.
// The existing sweep shader consults active_mask before writing each component.
@group(0) @binding(0) var<storage,read> residual:array<f32>;
@group(0) @binding(1) var<storage,read_write> active_mask:array<u32>;
@group(0) @binding(2) var<storage,read_write> history:array<f32>;

@compute @workgroup_size(1)
fn main() {
    let j=u32(history[0]);
    for(var i=0u;i<active_mask[3];i++){
        let x=residual[i];
        history[4u+3u*j+i]=x;
        if j==0u { history[1u+i]=x*0.1; }
        if !(x>history[1u+i]) { active_mask[i]=0u; }
        history[16u+3u*j+i]=f32(active_mask[i]);
    }
    history[0]=f32(j+1u);
}
