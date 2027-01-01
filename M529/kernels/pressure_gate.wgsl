// One convergence, restart and next-block decision per true-residual audit.
// The host dispatches the requested block and cross-checks boundary decisions.
@group(0) @binding(0) var<storage,read> raw:array<f32>;
@group(0) @binding(1) var<storage,read> scale:array<f32>;
@group(0) @binding(2) var<storage,read_write> state:array<f32>;

@compute @workgroup_size(1)
fn main() {
    let err=raw[0]/(scale[0]+1.e-30);
    let first=state[0]==0.;
    if first { state[1]=max(1.e-7,err*0.01); }
    let tol=state[1];
    var width=0.;
    if err>tol {width=select(select(1.,2.,err>2.*tol),4.,err>12.*tol);}
    state[0]=1.;
    state[2]=width;
    state[3]=select(0.,1.,!first && err>tol && err>=0.98*state[4]);
    state[4]=err;
    state[5]=raw[0];
}
