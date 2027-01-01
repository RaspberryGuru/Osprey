struct Face { s: vec4f, center: vec4f, delta: vec4f }
struct Equation { diag:vec4f, rhs:vec4f }
const nu=1.51e-5;
fn strain2(a:vec3f,b:vec3f,c:vec3f)->f32{
    let shear=vec3f(a.y+b.x,a.z+c.x,b.z+c.y);
    let normal=vec3f(a.x,b.y,c.z);
    return 2.*dot(normal,normal)+dot(shear,shear);
}
fn f2(k:f32,w:f32,y:f32)->f32{
    let q=min(100.,max((2./0.09)*sqrt(k)/(w*y),500.*nu/(y*y*w)));
    return tanh(min(10.,q*q));
}
fn f1(k:f32,w:f32,y:f32,cd:f32)->f32{
    let a=sqrt(k)/(0.09*w*y);
    let b=500.*nu/(y*y*w);
    let c=4.*0.856*k/(max(cd,1e-10)*y*y);
    let t=min(2.,min(max(a,b),c));
    return tanh(min(10.,t*t*t*t));
}
