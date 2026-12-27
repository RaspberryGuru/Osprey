// D3Q19 regularized Smagorinsky collision. g_i = f_i - w_i.
// Shared per-cell equations for CUDA and local CPU verification.
#ifdef __CUDACC__
#define FUNC __device__ __forceinline__
#define CONST __device__ __constant__
#else
#include <cmath>
using std::sqrt;
#define FUNC inline
#define CONST static const
#endif
CONST int ex[19]={0,1,-1,0,0,0,0, 1,-1,1,-1, 1,-1,1,-1,0,0,0,0};
CONST int ey[19]={0,0,0,1,-1,0,0, 1,-1,-1,1, 0,0,0,0,1,-1,1,-1};
CONST int ez[19]={0,0,0,0,0,1,-1, 0,0,0,0, 1,-1,-1,1,1,-1,-1,1};
CONST int opp[19]={0,2,1,4,3,6,5,8,7,10,9,12,11,14,13,16,15,18,17};
CONST int reflectY[19]={0,1,2,4,3,5,6,9,10,7,8,11,12,13,14,18,17,16,15};
FUNC float wt(int i){return i==0?1.f/3.f:(i<7?1.f/18.f:1.f/36.f);}
FUNC float eq(int i,float dr,float u,float v,float w) {
 float h=ex[i]*u+ey[i]*v+ez[i]*w;
 return wt(i)*(dr+(1.f+dr)*(3.f*h+4.5f*h*h-1.5f*(u*u+v*v+w*w)));
}
FUNC float sponge(int n,int gap){
 float r=gap<n ? 1.f-float(gap)/n:0.f;
 return r*r;
}
static const float* links;
FUNC void cell(int j, const float* a,float* b,const unsigned char* solid,int X,int Y,int Z,
 float U,float W,float tau0,float dx,float x0,float z0,double* forces,int sample,int init,int* bad) {
 const int Xy=X*Y,N=Xy*Z;
 int x=j%X,y=(j/X)%Y,z=j/Xy;
 if(init || solid[j]){
  #pragma unroll
  for(int i=0;i<19;i++) b[i*N+j]=solid[j]?0.f:eq(i,0.f,U,0.f,W);
  return;
 }
 float dr=0,ux=0,uy=0,uz=0,xx=0,yy=0,zz=0,xy=0,xz=0,yz=0,fx=0,fz=0;
 #pragma unroll
 for(int i=0;i<19;i++){
  int cx=ex[i],cy=ey[i],cz=ez[i],xs=x-cx,ys=y-cy,zs=z-cz;
  ys=0; bool mirror=false;
  int k=xs+(mirror?0:ys)*X+zs*Xy;
  float g;
  if(xs<0||xs>=X||ys>=Y||zs<0||zs>=Z)g=eq(i,0.f,U,0.f,W);
  else if(solid[k]){
   float out=a[opp[i]*N+j];
   float q=links[(cx+1+3*(cz+1))*N+j];
   g=out;
   if(q<.5f){
     int next=j+cx+cz*X;
     if(!solid[next])g=(2.f*q)*out+(1.f-2.f*q)*a[opp[i]*N+next];
   }else if(q>.5f){
     g=(out+(2.f*q-1.f)*a[i*N+j])/(2.f*q);
   }
   // Half-way bounce-back, subtract uniform hydrostatic stress (closed body).
   fx-=cx*(out+g); fz-=cz*(out+g);
  }else g=a[(mirror?reflectY[i]:i)*N+k];
  dr+=g;ux+=cx*g;uy+=cy*g;uz+=cz*g;
  xx+=cx*cx*g;yy+=cy*cy*g;zz+=cz*cz*g;
  xy+=cx*cy*g;xz+=cx*cz*g;yz+=cy*cz*g;
 }
 if(sample&&(fx!=0.f||fz!=0.f)){
  double my=(z0+(z+.5f)*dx)*fx-(x0+(x+.5f)*dx-.079f)*fz;
#ifdef __CUDACC__
  atomicAdd(forces+0,(double)fx);atomicAdd(forces+1,(double)fz);atomicAdd(forces+2,my);
#else
  forces[0]+=fx;forces[1]+=fz;forces[2]+=my;
#endif
 }
 float inv=1.f/(1.f+dr),u=ux*inv,v=uy*inv,w=uz*inv;
 if(!(dr>-.25f && dr<.25f && u*u+v*v+w*w<.09f)){
#ifdef __CUDACC__
  atomicExch(bad,1);
#else
  *bad=1;
#endif
 }
 xx-=dr/3.f+ux*u;yy-=dr/3.f+uy*v;zz-=dr/3.f+uz*w;
 xy-=ux*v;xz-=ux*w;yz-=uy*w;
 float norm=sqrtf(2.f*(xx*xx+yy*yy+zz*zz+2.f*(xy*xy+xz*xz+yz*yz)));
 float tau=.5f*(tau0+sqrtf(tau0*tau0+18.f*.16f*.16f*norm*inv));
 int m=Z/10;
 int sep=x;
 if(X-1-x<sep)sep=X-1-x;
 
 if(z<sep)sep=z;
 if(Z-1-z<sep)sep=Z-1-z;
 float s=.20f*sponge(m,sep);
 #pragma unroll
 for(int i=0;i<19;i++){
  int cx=ex[i],cy=ey[i],cz=ez[i];
  float fneq=4.5f*wt(i)*((cx*cx-1.f/3.f)*xx+(cy*cy-1.f/3.f)*yy+(cz*cz-1.f/3.f)*zz+
    2.f*(cx*cy*xy+cx*cz*xz+cy*cz*yz));
  float post=eq(i,dr,u,v,w)+(1.f-1.f/tau)*fneq;
  b[i*N+j]=post+s*(eq(i,0.f,U,0.f,W)-post);
 }
}
#ifdef __CUDACC__
extern "C" __global__ void advance(const float* a,float* b,const unsigned char* solid,
 int X,int Y,int Z,float U,float W,float tau0,float dx,float x0,float z0,
 double* forces,int sample,int init,int* bad){
 int j=blockIdx.x*blockDim.x+threadIdx.x;
 if(j<X*Y*Z)cell(j,a,b,solid,X,Y,Z,U,W,tau0,dx,x0,z0,forces,sample,init,bad);
}
#else
extern "C" void bindwalls(const float* q){links=q;}
extern "C" void cpu(const float* a,float* b,const unsigned char* solid,int X,int Y,int Z,
 float U,float W,float tau0,float dx,float x0,float z0,double* forces,int sample,int init,int* bad){
 for(int j=0;j<X*Y*Z;j++)cell(j,a,b,solid,X,Y,Z,U,W,tau0,dx,x0,z0,forces,sample,init,bad);
}
#endif
