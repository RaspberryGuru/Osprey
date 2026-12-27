#include <algorithm>
// FP64 shifted D3Q19 populations. CPU and CUDA share the same routines.
#ifdef __CUDACC__
#define FN __device__ __forceinline__
#define KERNEL extern "C" __global__ void
#define CONST __constant__ __device__
#define LOOP for(int t=blockIdx.x*blockDim.x+threadIdx.x;t<count;t+=gridDim.x*blockDim.x)
#else
#include <cmath>
#define FN inline
#define KERNEL extern "C" void
#define CONST static const
#define LOOP for(int t=0;t<count;t++)
#endif
CONST int ex[19]={0,1,-1,0,0,0,0,1,-1,1,-1,1,-1,1,-1,0,0,0,0};
CONST int ey[19]={0,0,0,1,-1,0,0,1,-1,-1,1,0,0,0,0,1,-1,1,-1};
CONST int ez[19]={0,0,0,0,0,1,-1,0,0,0,0,1,-1,-1,1,1,-1,-1,1};
CONST int op[19]={0,2,1,4,3,6,5,8,7,10,9,12,11,14,13,16,15,18,17};
CONST int ry[19]={0,1,2,4,3,5,6,9,10,7,8,11,12,13,14,18,17,16,15};
FN double wt(int i){return i==0?1./3.:(i<7?1./18.:1./36.);}
FN double eq(int i,double d,double u,double v,double w){
 double h=ex[i]*u+ey[i]*v+ez[i]*w;
 return wt(i)*(d+(1+d)*(3*h+4.5*h*h-1.5*(u*u+v*v+w*w)));
}
FN void add(double* f,double x){
#ifdef __CUDACC__
 atomicAdd(f,x);
#else
 *f+=x;
#endif
}
KERNEL init(int count,double *a,double U,double W){
 LOOP {
  #pragma GCC unroll 19
  for(int i=0;i<19;i++)a[i*count+t]=eq(i,0,U,0,W);
 }
}
template<bool bulk> inline void run(int count,const int* list,const double* __restrict__ a,double* __restrict__ b,
 const int* tag,const double* q,int X,int Y,int Z,double dx,double x0,double z0,
 double U,double W,double tau0,int outer,int wall,double* F,int* bad){
 int P=X*Y,N=P*Z;
 for(int t=bulk?X+1:0;t<(bulk?N-X-1:count);t++){
  int j=bulk?t:list[t],x=j%X,y=(j/X)%Y,z=j/P;
  int code=(!bulk&&wall)?tag[j]:0;
  if(code<0)continue;
  double leak=0,d=0,u=0,v=0,w=0,A=0,B=0,C=0,D=0,E=0,G=0,fx=0,fz=0;
  #pragma GCC unroll 19
  for(int i=0;i<19;i++){
    int cx=ex[i],cy=ey[i],cz=ez[i],xx=x-cx,yy=0,zz=z-cz;
    int k=xx+(yy<0?0:yy)*X+zz*P;
    double h;
    if(!bulk&&(xx<0||xx>=X||yy>=Y||zz<0||zz>=Z))h=eq(i,0,U,0,W);
    else if(code>0&&q[(code-1)*19+i]>0){
     double out=a[op[i]*N+j],r=q[(code-1)*19+i];h=out;
     if(r<.5){
      int next=j+cx+cz*P;
      if(tag[next]>=0 && q[(code-1)*19+op[i]]==0)h=2*r*out+(1-2*r)*a[op[i]*N+next];
     }else if(r>.5)h=(out+(2*r-1)*a[i*N+j])/(2*r);
     leak+=h-out;fx-=cx*(h+out);fz-=cz*(h+out);
    }else h=a[(yy<0?ry[i]:i)*N+k];
    d+=h;u+=cx*h;v+=cy*h;w+=cz*h;
    A+=cx*cx*h;B+=cy*cy*h;C+=cz*cz*h;D+=cx*cy*h;E+=cx*cz*h;G+=cy*cz*h;
  }
  if(code>0){
   d-=leak;
   add(F,fx);add(F+1,fz);add(F+2,(z0+(z+.5)*dx+.052)*fx-(x0+(x+.5)*dx-.079)*fz);
  }
  double inv=1/(1+d);
  A-=d/3+u*u*inv;B-=d/3+v*v*inv;C-=d/3+w*w*inv;
  D-=u*v*inv;E-=u*w*inv;G-=v*w*inv;
  u*=inv;v*=inv;w*=inv;
  if(!bulk&&!(d>-.20&&d<.20&&u*u+v*v+w*w<.09)){
#ifdef __CUDACC__
   atomicExch(bad,1);
#else
   *bad=1;
#endif
  }
  double norm=sqrt(2*(A*A+B*B+C*C+2*(D*D+E*E+G*G)));
  double tau=.5*(tau0+sqrt(tau0*tau0+18*.16*.16*norm*inv));
  double s=0;
  if(!bulk&&outer){
   int edge=x;
   if(X-1-x<edge)edge=X-1-x;
   
   if(z<edge)edge=z;
   if(Z-1-z<edge)edge=Z-1-z;
   if(edge<outer)s=.2*(1.-edge/double(outer))*(1.-edge/double(outer));
  }
  #pragma GCC unroll 19
  for(int i=0;i<19;i++){
    int cx=ex[i],cy=ey[i],cz=ez[i];
    double res=4.5*wt(i)*((cx*cx-1./3)*A+(cy*cy-1./3)*B+(cz*cz-1./3)*C+
                   2*(cx*cy*D+cx*cz*E+cy*cz*G));
    double h=eq(i,d,u,v,w)+(1-1/tau)*res;
    b[i*N+j]=h+s*(eq(i,0,U,0,W)-h);
  }
 }
}

void interior(const double* __restrict__ a, double* __restrict__ b, int X, int N, double tau0,double U,double W,double* __restrict__ blend,double* __restrict__ freeeq){
#pragma omp simd
for(int j=X+1;j<N-X-1;j++){
double d=0,u=0,w=0,A=0,B=0,C=0,H=0;
double f0=a[0*N+j-(0)-(0)*X];
d += (1)*f0;
double f1=a[1*N+j-(1)-(0)*X];
d += (1)*f1;
u += (1)*f1;
A += (1)*f1;
double f2=a[2*N+j-(-1)-(0)*X];
d += (1)*f2;
u += (-1)*f2;
A += (1)*f2;
double f3=a[3*N+j-(0)-(0)*X];
d += (1)*f3;
B += (1)*f3;
double f4=a[4*N+j-(0)-(0)*X];
d += (1)*f4;
B += (1)*f4;
double f5=a[5*N+j-(0)-(1)*X];
d += (1)*f5;
w += (1)*f5;
C += (1)*f5;
double f6=a[6*N+j-(0)-(-1)*X];
d += (1)*f6;
w += (-1)*f6;
C += (1)*f6;
double f7=a[7*N+j-(1)-(0)*X];
d += (1)*f7;
u += (1)*f7;
A += (1)*f7;
B += (1)*f7;
double f8=a[8*N+j-(-1)-(0)*X];
d += (1)*f8;
u += (-1)*f8;
A += (1)*f8;
B += (1)*f8;
double f9=a[9*N+j-(1)-(0)*X];
d += (1)*f9;
u += (1)*f9;
A += (1)*f9;
B += (1)*f9;
double f10=a[10*N+j-(-1)-(0)*X];
d += (1)*f10;
u += (-1)*f10;
A += (1)*f10;
B += (1)*f10;
double f11=a[11*N+j-(1)-(1)*X];
d += (1)*f11;
u += (1)*f11;
w += (1)*f11;
A += (1)*f11;
C += (1)*f11;
H += (1)*f11;
double f12=a[12*N+j-(-1)-(-1)*X];
d += (1)*f12;
u += (-1)*f12;
w += (-1)*f12;
A += (1)*f12;
C += (1)*f12;
H += (1)*f12;
double f13=a[13*N+j-(1)-(-1)*X];
d += (1)*f13;
u += (1)*f13;
w += (-1)*f13;
A += (1)*f13;
C += (1)*f13;
H += (-1)*f13;
double f14=a[14*N+j-(-1)-(1)*X];
d += (1)*f14;
u += (-1)*f14;
w += (1)*f14;
A += (1)*f14;
C += (1)*f14;
H += (-1)*f14;
double f15=a[15*N+j-(0)-(1)*X];
d += (1)*f15;
w += (1)*f15;
B += (1)*f15;
C += (1)*f15;
double f16=a[16*N+j-(0)-(-1)*X];
d += (1)*f16;
w += (-1)*f16;
B += (1)*f16;
C += (1)*f16;
double f17=a[17*N+j-(0)-(-1)*X];
d += (1)*f17;
w += (-1)*f17;
B += (1)*f17;
C += (1)*f17;
double f18=a[18*N+j-(0)-(1)*X];
d += (1)*f18;
w += (1)*f18;
B += (1)*f18;
C += (1)*f18;
double r=1+d,inv=1/r;
A-=d/3+u*u*inv;B-=d/3;C-=d/3+w*w*inv;H-=u*w*inv;
u*=inv;w*=inv;
double norm=sqrt(2*(A*A+B*B+C*C+2*H*H));
double tau=.5*(tau0+sqrt(tau0*tau0+18*.16*.16*norm*inv));
double ss=blend[j];double m=(1-1/tau)*4.5;
double delta=d-1.5*r*(u*u+w*w),tr=(A+B+C)/3;
{double h=(0)*u+(0)*w;
 double g=(delta+r*(3*h+4.5*h*h)+m*(0*A+0*B+0*C-tr+(0)*H))/3.;
 b[0*N+j]=g+ss*(freeeq[0]-g);}
{double h=(1)*u+(0)*w;
 double g=(delta+r*(3*h+4.5*h*h)+m*(1*A+0*B+0*C-tr+(0)*H))/18.;
 b[1*N+j]=g+ss*(freeeq[1]-g);}
{double h=(-1)*u+(0)*w;
 double g=(delta+r*(3*h+4.5*h*h)+m*(1*A+0*B+0*C-tr+(0)*H))/18.;
 b[2*N+j]=g+ss*(freeeq[2]-g);}
{double h=(0)*u+(0)*w;
 double g=(delta+r*(3*h+4.5*h*h)+m*(0*A+1*B+0*C-tr+(0)*H))/18.;
 b[3*N+j]=g+ss*(freeeq[3]-g);}
{double h=(0)*u+(0)*w;
 double g=(delta+r*(3*h+4.5*h*h)+m*(0*A+1*B+0*C-tr+(0)*H))/18.;
 b[4*N+j]=g+ss*(freeeq[4]-g);}
{double h=(0)*u+(1)*w;
 double g=(delta+r*(3*h+4.5*h*h)+m*(0*A+0*B+1*C-tr+(0)*H))/18.;
 b[5*N+j]=g+ss*(freeeq[5]-g);}
{double h=(0)*u+(-1)*w;
 double g=(delta+r*(3*h+4.5*h*h)+m*(0*A+0*B+1*C-tr+(0)*H))/18.;
 b[6*N+j]=g+ss*(freeeq[6]-g);}
{double h=(1)*u+(0)*w;
 double g=(delta+r*(3*h+4.5*h*h)+m*(1*A+1*B+0*C-tr+(0)*H))/36.;
 b[7*N+j]=g+ss*(freeeq[7]-g);}
{double h=(-1)*u+(0)*w;
 double g=(delta+r*(3*h+4.5*h*h)+m*(1*A+1*B+0*C-tr+(0)*H))/36.;
 b[8*N+j]=g+ss*(freeeq[8]-g);}
{double h=(1)*u+(0)*w;
 double g=(delta+r*(3*h+4.5*h*h)+m*(1*A+1*B+0*C-tr+(0)*H))/36.;
 b[9*N+j]=g+ss*(freeeq[9]-g);}
{double h=(-1)*u+(0)*w;
 double g=(delta+r*(3*h+4.5*h*h)+m*(1*A+1*B+0*C-tr+(0)*H))/36.;
 b[10*N+j]=g+ss*(freeeq[10]-g);}
{double h=(1)*u+(1)*w;
 double g=(delta+r*(3*h+4.5*h*h)+m*(1*A+0*B+1*C-tr+(2)*H))/36.;
 b[11*N+j]=g+ss*(freeeq[11]-g);}
{double h=(-1)*u+(-1)*w;
 double g=(delta+r*(3*h+4.5*h*h)+m*(1*A+0*B+1*C-tr+(2)*H))/36.;
 b[12*N+j]=g+ss*(freeeq[12]-g);}
{double h=(1)*u+(-1)*w;
 double g=(delta+r*(3*h+4.5*h*h)+m*(1*A+0*B+1*C-tr+(-2)*H))/36.;
 b[13*N+j]=g+ss*(freeeq[13]-g);}
{double h=(-1)*u+(1)*w;
 double g=(delta+r*(3*h+4.5*h*h)+m*(1*A+0*B+1*C-tr+(-2)*H))/36.;
 b[14*N+j]=g+ss*(freeeq[14]-g);}
{double h=(0)*u+(1)*w;
 double g=(delta+r*(3*h+4.5*h*h)+m*(0*A+1*B+1*C-tr+(0)*H))/36.;
 b[15*N+j]=g+ss*(freeeq[15]-g);}
{double h=(0)*u+(-1)*w;
 double g=(delta+r*(3*h+4.5*h*h)+m*(0*A+1*B+1*C-tr+(0)*H))/36.;
 b[16*N+j]=g+ss*(freeeq[16]-g);}
{double h=(0)*u+(-1)*w;
 double g=(delta+r*(3*h+4.5*h*h)+m*(0*A+1*B+1*C-tr+(0)*H))/36.;
 b[17*N+j]=g+ss*(freeeq[17]-g);}
{double h=(0)*u+(1)*w;
 double g=(delta+r*(3*h+4.5*h*h)+m*(0*A+1*B+1*C-tr+(0)*H))/36.;
 b[18*N+j]=g+ss*(freeeq[18]-g);}
}}
KERNEL tick(int steps,int X,int Z,double U,double W,double tau,int sponge,int count,int* ls,int* tag,double* q,double* F,int* bad,int fast,double* M,int start){
 int N=X*Z;
 double *a=new double[19*N](),*b=new double[19*N]();
 init(N,a,U,W);
 double* blend=new double[N]();double fr[19];init(1,fr,U,W);
 for(int j=0;j<N;j++){
  int x=j%X,z=j/X;
  int d=std::min(std::min(x,X-1-x),std::min(z,Z-1-z));
  blend[j]=d<sponge?.20*(1.-d/double(sponge))*(1.-d/double(sponge)):0.;
 }
 for(int t=0;t<steps;t++){
 if(fast)interior(a,b,X,N,tau,U,W,blend,fr);
 run<false>(count,ls,a,b,tag,q,X,1,Z,1.,0.,0.,U,W,tau,sponge,1,F+4*t,bad);

 if(t>=start){
 // sum the initial and final stored momentum plus net inward transport across four cuts
 for(int z=Z/4;z<Z-Z/4;z++){
   for(int x=X/4;x<X-X/4;x++){
     int j=x+X*z;
     if(tag[j]<0)continue;
     bool face=x==X/4 || x==X-X/4-1 || z==Z/4 || z==Z-Z/4-1;
     if(face || t==start || t==steps-1){
       for(int i=0;i<19;i++){
         int r=x+ex[i],v=z+ez[i],k=j+N*i;
         double delta=(t==start?a[k]:0.)-(t==steps-1?b[k]:0.);
         if(r<X/4||r>=X-X/4||v<Z/4||v>=Z-Z/4){
           double in=a[op[i]*N+r+X*v];
           delta-=a[k]+in;
         }
         M[0]+=ex[i]*delta; M[1]+=ez[i]*delta;
       }
     }
     if((t-start)%4<2){
       double d=0,u=0,w=0;
       for(int i=0;i<19;i++){double h=a[j+i*N]; d+=h;u+=ex[i]*h;w+=ez[i]*h;}
       M[j+3]+=d;M[j+3+N]+=u/(1+d);M[j+3+2*N]+=w/(1+d);
     }
   }
 }
 if((t-start)%4<2)M[2]++;
 }
 auto tmp=a;a=b;b=tmp;
 if(*bad){*bad=t+1;break;}
 }
 delete[] blend;delete[] a;delete[] b;
}
