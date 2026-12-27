from pathlib import Path
import subprocess
s=Path('air.cu').read_text().split('// Interpolate')[0]
s=s.replace('yy=y-cy','yy=0').replace('if(Y-1-y<edge)edge=Y-1-y;','').replace('+(y+cy<0?0:cy)*X','').replace('(y+cy<0?ry[op[i]]:op[i])','op[i]')
s=s.replace('code>0&&tag[k]<0','code>0&&q[(code-1)*19+i]>0').replace('if(tag[next]>=0)','if(tag[next]>=0 && q[(code-1)*19+op[i]]==0)')
s=s.replace('fx-=cx*(h+out);','F[3]+=h-out;fx-=cx*(h+out);')
s=s.replace('edge<8','edge<outer').replace('edge/8.','edge/double(outer)')
s=s.replace('KERNEL flow(', 'template<bool bulk> inline void run(')
s=s.replace(' LOOP {\n  int j=list[t]', ' for(int t=bulk?X+1:0;t<(bulk?N-X-1:count);t++){\n  int j=bulk?t:list[t]')
s=s.replace('int code=wall?', 'int code=(!bulk&&wall)?').replace('if(xx<0','if(!bulk&&(xx<0').replace('zz>=Z)h','zz>=Z))h')
s=s.replace('if(!(d>', 'if(!bulk&&!(d>').replace('if(outer){','if(!bulk&&outer){')
s=s.replace('#pragma unroll 1','#pragma GCC unroll 19').replace('#pragma unroll','#pragma GCC unroll 19').replace('const double* a,double* b','const double* __restrict__ a,double* __restrict__ b')
s+="""
KERNEL tick(int steps,int X,int Z,double U,double W,double tau,int sponge,int count,int* ls,int* tag,double* q,double* F,int* bad,int fast){
 int N=X*Z;
 double *a=new double[19*N](),*b=new double[19*N]();
 init(N,a,U,W);
 for(int t=0;t<steps;t++){
 if(fast)run<true>(count,ls,a,b,tag,q,X,1,Z,1.,0.,0.,U,W,tau,sponge,1,F+4*t,bad);
 run<false>(count,ls,a,b,tag,q,X,1,Z,1.,0.,0.,U,W,tau,sponge,1,F+4*t,bad);
 auto tmp=a;a=b;b=tmp;
 if(*bad){*bad=t+1;break;}
 }
 delete[] a;delete[] b;
}
"""
Path('slice.cpp').write_text(s)
subprocess.run(['g++','-march=native','-O3','-ffast-math','-std=c++17','-fPIC','-shared','slice.cpp','-o','slice.so'],check=True)
