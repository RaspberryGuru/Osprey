import ctypes as c
import numpy as np, tempfile, subprocess
from pathlib import Path
def cpu_test():
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)/'cpu.so'
        subprocess.run(['g++','-std=c++14','-O3','-shared','-fPIC','-x','c++','lbm.cu','-o',str(p)],check=True)
        step=c.CDLL(str(p)).cpu
        step.restype=None
        step.argtypes=[c.c_void_p]*3+[c.c_int]*3+[c.c_float]*6+[c.c_void_p,c.c_int,c.c_int,c.c_void_p]
        X,Y,Z=40,14,24
        mask=np.zeros((Z,Y,X),np.uint8)
        a=np.empty((19,Z,Y,X),np.float32);b=np.empty_like(a)
        forces=np.zeros(3,np.float64);flag=np.zeros(1,np.int32)
        def tick(init=False,speed=.055):
            nonlocal a,b
            forces.fill(0)
            step(a.ctypes.data,b.ctypes.data,mask.ctypes.data,X,Y,Z,speed,0,.50004,.008,-.1,-.096,forces.ctypes.data,1,int(init),flag.ctypes.data)
            assert flag[0]==0 and np.isfinite(forces).all()
            a,b=b,a
        tick(True);reference=a.copy()
        for i in range(30):tick()
        drift=float(np.max(abs(reference-a)))
        assert drift<3e-6 and not forces.any()
        mask[10:14,:5,15:19]=1
        tick(True,0);tick(False,0)
        assert not forces.any()
        tick(True);tick()
        assert forces[0]>0 and abs(forces[1])<1e-5
        for i in range(24):tick()
        image=a.copy()
        for i in range(75):tick()
        final=a.copy()
        a[:]=image
        for i in range(75):tick()
        assert np.array_equal(a,final)
        print(f'CPU equation checks passed. Uniform drift {drift:.2g}, zero flow, positive obstacle drag and exact restart.')
if __name__=='__main__':cpu_test()
