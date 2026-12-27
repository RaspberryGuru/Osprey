"""Short CPU reproduction of A07 startup using the kernel source. No GPU costs."""
from pathlib import Path
import os,sys,ctypes as c, tempfile,subprocess,numpy as np,json
base=Path(__file__).resolve().parent
os.chdir(base.parent);sys.path.insert(0,str(base.parent))
from pilot import raster,plane_scale,condition
r=json.load(open(sys.argv[1]));assert r['case']=='A07_8mm_0.055'
dx=.008; steps,u=condition(dx,.055); a=np.radians(8.)
M,x0,z0=raster([0]*4,dx)
# 40+ cells from solid to all artificial boundaries, except original symmetry.
# No flow signal from the body can return from an artificial boundary in 32 steps.
mask=np.ascontiguousarray(M[32:160,:156,40:304]);assert mask.sum()==M.sum()
Z,Y,X=mask.shape
param=[u*np.cos(a),u*np.sin(a),.5+3*1.51e-5*u/(14*dx),dx,x0+40*dx,z0+32*dx]
with tempfile.TemporaryDirectory() as td:
 p=Path(td)/'cpu.so'
 subprocess.run(['g++','-std=c++14','-march=native','-O3','-shared','-fPIC','-x','c++','lbm.cu','-o',str(p)],check=True)
 step=c.CDLL(str(p)).cpu
 step.restype=None
 step.argtypes=[c.c_void_p]*3+[c.c_int]*3+[c.c_float]*6+[c.c_void_p,c.c_int,c.c_int,c.c_void_p]
 a=np.empty((19,Z,Y,X),np.float32);b=np.empty_like(a)
 f=np.zeros(3);flag=np.zeros(1,np.int32)
 rows=[]
 for i in range(33):
  f.fill(0)
  step(a.ctypes.data,b.ctypes.data,mask.ctypes.data,X,Y,Z,*param,f.ctypes.data,1,int(i==0),flag.ctypes.data)
  a,b=b,a
  assert not flag[0],i
  if i:
   vec=plane_scale(8,dx,u)@f
   rows.append([i,i/steps,*vec])
   if i in (15,16,17,31,32):print(i,vec,flush=True)
 np.savetxt(base/'startup.csv',rows,delimiter=',',header='step,time_s,D_N,L_N,Cm_raw',comments='')
 vals=np.array(rows)[:,2:]
 print('difference from GPU at 16 and 32',vals[15::16]-np.asarray(r['history'][:2])[:,1:])
 print('means over steps 17 to 32, odd, even, all',vals[16::2].mean(0),vals[17::2].mean(0),vals[16:].mean(0))
