"""Exploratory deformation. Positive incidence raises the leading edge relative to the trailing edge."""
from wall import arr
import sys, numpy as np
from pathlib import Path
def smooth(t):
 t=np.clip(t,0.,1.);return t*t*(3-2*t)
def move(pts,inc,camber,tail=0):
 x,y,z=pts.T
 b=np.minimum(abs(y),.9)
 blend=smooth((abs(y)-.035)/.18)*(1-smooth((abs(y)-.92)/.22))
 fwd=smooth((x+.19)/.17)
 aft=1-smooth((x-.27)/.21)
 env=blend*fwd*aft*(1-smooth((abs(z)-.063)/.23))
 # Taper the rotation in the shoulder and outside the wing. Vertical shear leaves planform fixed.
 dz=-np.tan(np.deg2rad(inc))*(x-.065)
 c=.260-.070*b/.9; l=np.clip((b-.774)/.126,0,1)
 le=.065-c/4+.118*l**3;te=.065+3*c/4-.028*l**4
 u=np.clip((x-le)/(te-le),0,1)
 # Smooth camber added to both skins. Slope is continuous at the chord ends.
 dz+=camber*c*np.sin(np.pi*u)**2*(1-.68*l**4)
 tail_env=smooth((x-.654)/.086)*(1-smooth((x-.853)/.091))*(1-smooth((abs(y)-.274)/.043))*(1-smooth((abs(z+.018)-.013)/.075))
 dt=-np.tan(np.deg2rad(tail))*(x-.775)*tail_env
 return pts+np.column_stack([np.zeros((len(z),2)),dz*env+dt])
if __name__=='__main__':
 folder=Path(sys.argv[1]);args=list(map(float,sys.argv[2:5]))
 p=folder/'constant/polyMesh/points';buf=p.read_bytes()
 vals,end=arr(buf,'<f8',3)
 v=vals.reshape(-1,3)
 v1=move(v,*args)
 assert np.max(abs(v1-v))<.045
 keep=((v[:,0]>.48)|(v[:,1]<.035))&(v[:,0]<.65)
 assert np.array_equal(v1[keep],v[keep])
 p.write_bytes(buf[:end-vals.nbytes]+v1.tobytes()+buf[end:])
 p=folder/'constant/triSurface/body.stl';buf=p.read_bytes()
 d=np.frombuffer(buf,dtype=[('n','<f4',3),('v','<f4',(3,3)),('att','<u2')],offset=84).copy()
 d['v']=move(d['v'].reshape(-1,3),*args).reshape(-1,3,3)
 v=d['v'].astype(float);nv=np.cross(v[:,1]-v[:,0],v[:,2]-v[:,0])
 mag=np.linalg.norm(nv,axis=1);assert mag.min()>0
 d['n']=nv/mag[:,None];p.write_bytes(buf[:84]+d.tobytes())
