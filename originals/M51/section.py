"""CPU-only D3Q19 translationally invariant span. A diagnostic, no full aircraft."""
import numpy as np,sys,ctypes as c,subprocess,time,os
from pathlib import Path
from scipy.interpolate import interp1d

def make():
    s=Path('lbm.cu').read_text()
    def change(a,b):
        nonlocal s
        assert s.count(a)==1,a
        s=s.replace(a,b)
    change('bool mirror=ys<0;','ys=0; bool mirror=false;')
    change('if(Y-1-y<sep)sep=Y-1-y;','')
    change('FUNC void cell','static const float* links;\nFUNC void cell')
    change('g=a[opp[i]*N+j];','''float out=a[opp[i]*N+j];
   float q=links[(cx+1+3*(cz+1))*N+j];
   g=out;
   if(q<.5f){
     int next=j+cx+cz*X;
     if(!solid[next])g=(2.f*q)*out+(1.f-2.f*q)*a[opp[i]*N+next];
   }else if(q>.5f){
     g=(out+(2.f*q-1.f)*a[i*N+j])/(2.f*q);
   }''')
    change('fx-=2.f*cx*g; fz-=2.f*cz*g;','fx-=cx*(out+g); fz-=cz*(out+g);')
    change('extern "C" void cpu(', 'extern "C" void bindwalls(const float* q){links=q;}\nextern "C" void cpu(')
    Path('section.cpp').write_text(s)
    subprocess.run(['g++','-std=c++14','-march=native','-O3','-shared','-fPIC','section.cpp','-o','section.so'],check=True)
def profile(camber):
    x=.5*(1-np.cos(np.linspace(0,np.pi,8193)))
    h=.6*(.2969*np.sqrt(x)-.126*x-.3516*x*x+.2843*x**3-.1036*x**4)
    p=np.where(x<.4,.4,.6)
    z=camber*(1-((x-.4)/p)**2)
    a=np.arctan(2*camber*(.4-x)/p**2)
    return np.column_stack((np.r_[x-h*np.sin(a),(x+h*np.sin(a))[::-1]],np.r_[z+h*np.cos(a),(z-h*np.cos(a))[::-1]]))
def geometry(n,off,camber,mult=1):
    X=6*n*mult;Z=4*n*mult
    x=(np.arange(X)+.5)/n-(3*mult-.5)
    z=(np.arange(Z)+.5-off)/n-2*mult
    p=profile(camber);i=p[:,0].argmin()
    top=interp1d(p[i:8193,0],p[i:8193,1],bounds_error=False,fill_value=-1)
    bottom=interp1d(np.r_[p[8193:,0],p[:i+1,0]],np.r_[p[8193:,1],p[:i+1,1]],bounds_error=False,fill_value=1)
    def inside(x,z):return (z<top(x))&(z>bottom(x))
    solid=inside(x[None,:],z[:,None])
    links=np.full((9,Z,X),.5,np.float32)
    count=0;fallback=0
    for cx in (-1,0,1):
        for cz in (-1,0,1):
            if cx==cz==0:continue
            r,s=np.where(~solid & np.roll(solid,(cz,cx),(0,1)))
            count+=len(r);fallback+=solid[r+cz,s+cx].sum()
            lo=np.zeros(len(r));hi=lo+1
            for _ in range(28):
                m=(lo+hi)*.5
                hit=inside(x[s]-cx*m/n,z[r]-cz*m/n)
                lo=np.where(hit,lo,m);hi=np.where(hit,m,hi)
            links[cx+1+3*(cz+1),r,s]=(lo+hi)*.5
    return solid.astype(np.uint8),links,count,fallback
def run(n,off,kind,angle=8.,camber=.02,conv=8,U=.03666572,mult=1):
    mult=int(mult)
    name=f'n{n}_s{off}_b{kind}_a{angle}_m{camber}_u{U}_d{mult}'
    mask,q,count,fb=geometry(n,off,camber,mult)
    if not kind:q.fill(.5)
    Z,X=mask.shape
    lib=c.CDLL('./section.so');lib.bindwalls(c.c_void_p(q.ctypes.data))
    tick=lib.cpu;tick.restype=None
    tick.argtypes=[c.c_void_p]*3+[c.c_int]*3+[c.c_float]*6+[c.c_void_p,c.c_int,c.c_int,c.c_void_p]
    a=np.empty((19,Z,X),np.float32);b=np.empty_like(a)
    ca=np.cos(np.radians(angle));sa=np.sin(np.radians(angle))
    params=[U*ca,U*sa,.5+3*U*n/210000,1/n,-(3*mult-.5),-2*mult-off/n]
    f=np.zeros(3);bad=np.zeros(1,np.int32);rows=[]
    start=time.monotonic()
    for i in range(int(np.ceil(conv*n/U))+1):
        f.fill(0)
        tick(a.ctypes.data,b.ctypes.data,mask.ctypes.data,X,1,Z,*params,f.ctypes.data,1,int(i==0),bad.ctypes.data)
        a,b=b,a
        if bad[0]:raise RuntimeError((name,'instability',i))
        if i:
            cd=(f[0]*ca+f[1]*sa)*2/(U*U*n)
            cl=(f[1]*ca-f[0]*sa)*2/(U*U*n)
            rows.append([i*U/n,cd,cl])
        if i%1000==0:print(name,i,round(time.monotonic()-start,1),flush=True)
    h=np.array(rows);np.savetxt(name+'.csv',h,delimiter=',',header='chords,CD,CL',comments='')
    print('RESULT',name,mask.sum(),count,fb,h[h[:,0]>conv/2,1:].mean(0),h[h[:,0]>conv*.75,1:].mean(0),flush=True)
if __name__=='__main__':
    if sys.argv[1]=='make':make()
    else:run(int(sys.argv[1]),float(sys.argv[2]),int(sys.argv[3]),*map(float,sys.argv[4:]))
