"""Under-resolved CPU stability probe only, never use forces for aircraft ranking."""
from mesh import raster
import numpy as np,ctypes as c,sys,time,tempfile,subprocess
from pathlib import Path
dx=.020
mask,x,z=raster([0]*4,dx)
Z,Y,X=mask.shape
with tempfile.TemporaryDirectory() as tmp:
 p=Path(tmp)/'cpu.so'
 subprocess.run(['g++','-std=c++14','-O3','-shared','-fPIC','-x','c++','lbm.cu','-o',str(p)],check=True)
 step=c.CDLL(str(p)).cpu
 step.restype=None
 step.argtypes=[c.c_void_p]*3+[c.c_int]*3+[c.c_float]*6+[c.c_void_p,c.c_int,c.c_int,c.c_void_p]
 a=np.empty((19,Z,Y,X),np.float32);b=np.empty_like(a)
 f=np.zeros(3);flag=np.zeros(1,np.int32)
 t=time.monotonic()
 for i in range(401):
  step(a.ctypes.data,b.ctypes.data,mask.ctypes.data,X,Y,Z,.055*np.cos(np.deg2rad(8)),.055*np.sin(np.deg2rad(8)),.5+3*1.51e-5*.055/(14*dx),dx,x,z,f.ctypes.data,0,int(i==0),flag.ctypes.data)
  a,b=b,a
  assert not flag[0],i
  if i%50==0:print(i,time.monotonic()-t,np.max(abs(a)),flush=True)
