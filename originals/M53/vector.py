# Generate a SIMD interior. Boundary and obstacle links still use the original scalar equations.
from pathlib import Path
from grid import E
import subprocess
s=Path('slice.cpp').read_text()
b=s.index('KERNEL tick')
v=['''void interior(const double* __restrict__ a, double* __restrict__ b, int X, int N, double tau0,double U,double W,double* __restrict__ blend,double* __restrict__ freeeq){
#pragma omp simd
for(int j=X+1;j<N-X-1;j++){
double d=0,u=0,w=0,A=0,B=0,C=0,H=0;''']
for i,(x,y,z) in enumerate(E):
 v.append(f'double f{i}=a[{i}*N+j-({x})-({z})*X];')
 for var,coeff in zip('duwABCH',[1,x,z,x*x,y*y,z*z,x*z]):
    if coeff:v.append(f'{var} += ({coeff})*f{i};')
v.append('''double r=1+d,inv=1/r;
A-=d/3+u*u*inv;B-=d/3;C-=d/3+w*w*inv;H-=u*w*inv;
u*=inv;w*=inv;
double norm=sqrt(2*(A*A+B*B+C*C+2*H*H));
double tau=.5*(tau0+sqrt(tau0*tau0+18*.16*.16*norm*inv));
double ss=blend[j];double m=(1-1/tau)*4.5;
double delta=d-1.5*r*(u*u+w*w),tr=(A+B+C)/3;''')
for i,(x,y,z) in enumerate(E):
 v.append(f'''{{double h=({x})*u+({z})*w;
 double g=(delta+r*(3*h+4.5*h*h)+m*({x*x}*A+{y*y}*B+{z*z}*C-tr+({2*x*z})*H))/{3 if i==0 else 18 if i<7 else 36}.;
 b[{i}*N+j]=g+ss*(freeeq[{i}]-g);}}''')
v.append('}}')
s=s[:b]+'\n'.join(v)+'\n'+s[b:]
s=s.replace(' init(N,a,U,W);',''' init(N,a,U,W);
 double* blend=new double[N]();double fr[19];init(1,fr,U,W);
 for(int j=0;j<N;j++){
  int x=j%X,z=j/X;
  int d=std::min(std::min(x,X-1-x),std::min(z,Z-1-z));
  blend[j]=d<sponge?.20*(1.-d/double(sponge))*(1.-d/double(sponge)):0.;
 }''').replace('delete[] a;', 'delete[] blend;delete[] a;')
s=s.replace('if(fast)run<true>(count,ls,a,b,tag,q,X,1,Z,1.,0.,0.,U,W,tau,sponge,1,F+4*t,bad);','if(fast)interior(a,b,X,N,tau,U,W,blend,fr);')
Path('vector.cpp').write_text('#include <algorithm>\n'+s)
subprocess.run(['g++','-march=native','-mprefer-vector-width=512','-std=c++17','-fopenmp-simd','-O3','-fopt-info-vec-optimized','-ffast-math','-fPIC','-shared','vector.cpp','-o','vector.so'],check=True)
