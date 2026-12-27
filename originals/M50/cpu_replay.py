from engine import *
import ctypes as c,subprocess,tempfile
def replay(name,steps=32):
    mm,n,dtype=CASES[name]
    m,x,z=geometry(mm);dx=mm/1000
    a=m[32:160,:156,40:304].copy() if mm==8 else m[54:202,:202,64:392].copy()
    assert a.sum()==m.sum()
    assert steps<=32
    x+=(40 if mm==8 else 64)*dx;z+=(32 if mm==8 else 54)*dx
    params,scale=parameters(name)
    with tempfile.TemporaryDirectory() as td:
        p=Path(td)/'cpu.so'
        subprocess.run(['g++','-std=c++14','-march=native','-O3','-shared','-fPIC','-x','c++','-','-o',str(p)],input=kernel(dtype).encode(),check=True)
        tick=c.CDLL(str(p)).cpu;tick.restype=None
        tick.argtypes=[c.c_void_p]*3+[c.c_int]*3+[c.c_double if dtype=='float64' else c.c_float]*6+[c.c_void_p,c.c_int,c.c_int,c.c_void_p]
        u=np.empty((19,a.size),dtype);v=np.empty_like(u)
        f=np.zeros(3);bad=np.zeros(1,np.int32);history=[]
        for i in range(steps+1):
            f.fill(0)
            tick(u.ctypes.data,v.ctypes.data,a.ctypes.data,*a.shape[::-1],*params,x,z,f.ctypes.data,1,int(i==0),bad.ctypes.data)
            u,v=v,u
            assert not bad[0]
            if i:history.append(scale@f)
        return np.array(history)
if __name__=='__main__':
    for name in sys.argv[1:]:
        h=replay(name);np.savetxt(name+'_cpu.csv',h,delimiter=',')
        if name=='baseline':
            ref=np.array([[-469.437258248,-120.681803767,1.61170289],[-333.564313365,-169.033876008,2.86555648]])
            np.testing.assert_allclose(h[15::16],ref,atol=.0002,rtol=0)
        print(name,'all',h.mean(0),'stride16',h[15::16].mean(0),flush=True)
