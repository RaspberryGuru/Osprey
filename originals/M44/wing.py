import numpy as np
from pathlib import Path
def export(f,t):
 a,b,c=t.transpose(1,0,2);n=np.cross(b-a,c-a);n/=np.linalg.norm(n,axis=1)[:,None]
 data=np.zeros(len(t),dtype=[('n','<3f'),('p','<f4',(3,3)),('id','<u2')]);data['n']=n;data['p']=t
 Path(f).write_bytes(bytes(80)+len(t).to_bytes(4,'little')+data.tobytes())
def wing():
 theta=np.arange(240)*np.pi/120;x=.5*(1-np.cos(theta));p=np.where(x<.4,.4,.6)
 m=.02*(1-((x-.4)/p)**2);ang=np.arctan(.04*(.4-x)/p**2)
 t=np.where(theta<np.pi,1,-1)*.6*(.2969*np.sqrt(x)-.126*x-.3516*x*x+.2843*x**3-.1036*x**4)
 last=None;tris=[]
 for y in np.linspace(-.05,.9,39):
  chord=.26-.07*y/.9
  a=np.c_[.065+chord*(x-.25-t*np.sin(ang)),y+0*x,chord*(m+t*np.cos(ang))]
  b=np.roll(a,-1,0)
  if last is not None:
   tris.extend([np.stack([last,a0,b],1),np.stack([last,b,a],1)])
  if y<-.049 or y>=.9:
   q=np.stack([a,b,a*0+[.15,y,.005]],1)
   tris.append(q if y<0 else q[:,::-1])
  last,a0=a,b
 t=np.concatenate(tris)
 print('vol',np.einsum('ij,ij->',t[:,0],np.cross(t[:,1],t[:,2]))/6)
 return t
if __name__=='__main__':export('W.stl',wing())
