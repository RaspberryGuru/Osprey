"""Continuous perturbations of the cached A07 half mesh. Lengths in metres."""
import numpy as np, re
from pathlib import Path

def smooth(x):
 x=np.clip(x,0.,1.)
 return x*x*(3.-2.*x)

def shifts(y,p):
 # Change at 670 mm, then at tip. Zero slope joins. Positive washout lifts TE.
 a=smooth((y-.503)/.167);b=smooth((y-.670)/.230)
 params=np.asarray(p)
 m,t,u,v=[x[...,None] for x in np.moveaxis(params,-1,0)]
 return ((a-b)*m+b*t)/100,(a-b)*u+b*v

def transform(xyz,p):
 x,y,z=xyz.T
 b=np.minimum(abs(y),.9)
 dc,tw=shifts(b,p)
 mask=(1-smooth((abs(y)-.915)/.17))*(1-smooth((abs(x-.122)-.178)/.225))*(1-smooth((abs(z)-.055)/.16))
 # Scale section about the quarter-chord and rotate with respect to flow axes.
 # Preserve the vertical offset of the existing upturned tip.
 h=.04*np.clip((b-.774)/.126,0,1)**2.35
 r=(1+dc)*np.exp(1j*np.deg2rad(tw))
 delta=mask*(r-1)*((x-.065)+1j*(z-h))
 return xyz+np.column_stack([delta.real,np.zeros_like(y),delta.imag])

def morph(d,p):
 f=d/'constant/polyMesh/points';raw=f.read_bytes()
 m=re.search(rb'\n(\d+)\n\(',raw);i=m.end();count=int(m[1])
 points=np.frombuffer(raw,'<f8',3*count,i).reshape(-1,3)
 new=transform(points,p)
 assert np.all(np.isfinite(new)) and np.max(abs(new-points))<.06
 assert np.array_equal(points[points[:,1]<=.503],new[points[:,1]<=.503])
 f.write_bytes(raw[:i]+new.astype('<f8').tobytes()+raw[i+new.nbytes:])
 f=d/'constant/triSurface/body.stl'
 raw=f.read_bytes()
 a=np.frombuffer(raw,dtype=[('n','<f4',3),('v','<f4',(3,3)),('att','<u2')],offset=84).copy()
 a['v'][:]=transform(a['v'].reshape(-1,3),p).reshape(-1,3,3)
 v=a['v'].astype(float)
 n=np.cross(v[:,1]-v[:,0],v[:,2]-v[:,0]);norm=np.linalg.norm(n,axis=1)
 assert np.all(norm>0)
 a['n']=n/norm[:,None]
 f.write_bytes(raw[:84]+a.tobytes())
