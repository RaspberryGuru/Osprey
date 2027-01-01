@group(0) @binding(0) var<storage,read> loads:array<vec4f>;
@group(0) @binding(1) var<storage,read_write> pressure:array<vec4f>;
@group(0) @binding(2) var<storage,read_write> shear:array<vec4f>;
@compute @workgroup_size(128)
fn main(@builtin(global_invocation_id) gid:vec3u){
    let i=gid.x;let n=arrayLength(&pressure);
    if i<n{pressure[i]=loads[i];shear[i]=loads[i+n];}
}
