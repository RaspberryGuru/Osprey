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
  #pragma unroll
  for(int i=0;i<19;i++)a[i*count+t]=eq(i,0,U,0,W);
 }
}
KERNEL flow(int count,const int* list,const double* a,double* b,
 const int* tag,const double* q,int X,int Y,int Z,double dx,double x0,double z0,
 double U,double W,double tau0,int outer,int wall,double* F,int* bad){
 int P=X*Y,N=P*Z;
 LOOP {
  int j=list[t],x=j%X,y=(j/X)%Y,z=j/P;
  int code=wall?tag[j]:0;
  if(code<0)continue;
  double d=0,u=0,v=0,w=0,A=0,B=0,C=0,D=0,E=0,G=0,fx=0,fz=0;
  #pragma unroll 1
  for(int i=0;i<19;i++){
    int cx=ex[i],cy=ey[i],cz=ez[i],xx=x-cx,yy=y-cy,zz=z-cz;
    int k=xx+(yy<0?0:yy)*X+zz*P;
    double h;
    if(xx<0||xx>=X||yy>=Y||zz<0||zz>=Z)h=eq(i,0,U,0,W);
    else if(code>0&&tag[k]<0){
     double out=a[op[i]*N+j],r=q[(code-1)*19+i];h=out;
     if(r<.5){
      int next=j+cx+cz*P+(y+cy<0?0:cy)*X;
      if(tag[next]>=0)h=2*r*out+(1-2*r)*a[(y+cy<0?ry[op[i]]:op[i])*N+next];
     }else if(r>.5)h=(out+(2*r-1)*a[i*N+j])/(2*r);
     fx-=cx*(h+out);fz-=cz*(h+out);
    }else h=a[(yy<0?ry[i]:i)*N+k];
    d+=h;u+=cx*h;v+=cy*h;w+=cz*h;
    A+=cx*cx*h;B+=cy*cy*h;C+=cz*cz*h;D+=cx*cy*h;E+=cx*cz*h;G+=cy*cz*h;
  }
  if(code>0){
   add(F,fx);add(F+1,fz);add(F+2,(z0+(z+.5)*dx+.052)*fx-(x0+(x+.5)*dx-.079)*fz);
  }
  double inv=1/(1+d);
  A-=d/3+u*u*inv;B-=d/3+v*v*inv;C-=d/3+w*w*inv;
  D-=u*v*inv;E-=u*w*inv;G-=v*w*inv;
  u*=inv;v*=inv;w*=inv;
  if(!(d>-.20&&d<.20&&u*u+v*v+w*w<.09)){
#ifdef __CUDACC__
   atomicExch(bad,1);
#else
   *bad=1;
#endif
  }
  double norm=sqrt(2*(A*A+B*B+C*C+2*(D*D+E*E+G*G)));
  double tau=.5*(tau0+sqrt(tau0*tau0+18*.16*.16*norm*inv));
  double s=0;
  if(outer){
   int edge=x;
   if(X-1-x<edge)edge=X-1-x;
   if(Y-1-y<edge)edge=Y-1-y;
   if(z<edge)edge=z;
   if(Z-1-z<edge)edge=Z-1-z;
   if(edge<8)s=.2*(1.-edge/8.)*(1.-edge/8.);
  }
  #pragma unroll
  for(int i=0;i<19;i++){
    int cx=ex[i],cy=ey[i],cz=ez[i];
    double res=4.5*wt(i)*((cx*cx-1./3)*A+(cy*cy-1./3)*B+(cz*cz-1./3)*C+
                   2*(cx*cy*D+cx*cz*E+cy*cz*G));
    double h=eq(i,d,u,v,w)+(1-1/tau)*res;
    b[i*N+j]=h+s*(eq(i,0,U,0,W)-h);
  }
 }
}
// Interpolate post-collision populations. Transfer conserved moments unchanged,
// rescale the non-equilibrium part for acoustic scaling at the molecular tau.
KERNEL exchange(int count,const int* list,const double* a,const double* b,double* out,
 int X,int Y,int Z,int Xf,int Yf,int Zf,int ox,int oy,int oz,
 int down,int mid,double ratio){
 int P=X*Y,N=P*Z,Pf=Xf*Yf,Nf=Pf*Zf;
 LOOP {
  int j=list[t],xx=down?X:Xf,yy=down?Y:Yf;
  int x=j%xx,y=(j/xx)%yy,z=j/(xx*yy);
  int sx=down?Xf:X,sp=down?Pf:P;
  int ix=down?2*(x-ox):ox+(x-1)/2;
  int iy=down?2*(y-oy):oy+(y-1)/2;
  int iz=down?2*(z-oz):oz+(z-1)/2;
  double wx=down?.5:((x&1)?.25:.75),wy=down?.5:((y&1)?.25:.75),wz=down?.5:((z&1)?.25:.75);
  if(!down&&y==0){iy=-1;wy=.75;}
  int st=down?Nf:N,dt=down?N:Nf;
  double h[19],d=0,u=0,v=0,w=0;
  #pragma unroll 1
  for(int i=0;i<19;i++){
    double val=0;
    #pragma unroll
    for(int c=0;c<8;c++){
     int l=iy+((c>>1)&1);
     int k=ix+(c&1)+(l<0?0:l)*sx+(iz+(c>>2))*sp+(l<0?ry[i]:i)*st;
     double weight=(c&1?wx:1-wx)*(c&2?wy:1-wy)*(c&4?wz:1-wz);
     val+=weight*(mid?.5*(a[k]+b[k]):a[k]);
    }
    h[i]=val;d+=val;u+=ex[i]*val;v+=ey[i]*val;w+=ez[i]*val;
  }
  double inv=1/(1+d);
  #pragma unroll
  for(int i=0;i<19;i++){
   double e=eq(i,d,u*inv,v*inv,w*inv);
   out[j+i*dt]=e+ratio*(h[i]-e);
  }
 }
}
