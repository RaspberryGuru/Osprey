# Add independent control-volume momentum and mean near-field sampling to the test driver.
from pathlib import Path
import subprocess
s=Path('vector.cpp').read_text().replace('int* bad,int fast){','int* bad,int fast,double* M,int start){')
s=s.replace(' auto tmp=a;', '''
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
 auto tmp=a;''')
Path('cv.cpp').write_text(s)
subprocess.run(['g++','-march=native','-mprefer-vector-width=512','-std=c++17','-fopenmp-simd','-O3','-ffast-math','-fPIC','-shared','cv.cpp','-o','cv.so'],check=True)
p=Path('vrun.py').read_text().replace('vector.so','cv.so')
p=p.replace('    tick(steps', '''    M=np.zeros(3*X*Z+3)
    t=(np.arange(steps)+1)*U/n
    k=int(np.count_nonzero(t<=trans/2))
    tick(steps''').replace('F,bad]],fast)','F,bad]],fast,ct.c_void_p(M.ctypes.data),k)')
p=p.replace('    return name,np.stack', '''    cv=np.array([[ca,sa],[-sa,ca]])@M[:2]*2/(n*U**2)/(steps-k)
    avg=np.array([cd[k:].mean(),cl[k:].mean()])
    print('control volume',cv,'wall',avg,'residual',max(abs(cv-avg)),flush=True)
    np.testing.assert_allclose(cv,avg,atol=1e-8,rtol=0)
    d,u,w=M[3:].reshape(3,Z,X)/M[2]
    xx=(np.arange(X)-off[0]+.5)*dx
    zz=(np.arange(Z)-off[1]+.5+shift)*dx
    name+='_'+str(int(trans))+'T'
    np.savez_compressed('raw/'+name+'.npz',cp=d*2/(3*U**2),ux=u/U,uz=w/U,x=xx,z=zz,solid=tag<0,cv=cv,avg=avg)
    return name,np.stack''')
Path('field.py').write_text(p)
