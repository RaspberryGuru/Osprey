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

def profile(y):
 b=abs(y);l=max(0,(b-774)/126);chord=260-70*b/900
 start=65-chord/4+118*l**3;end=65+chord*.75-28*l**4
 x=(1-np.cos(np.linspace(0,np.pi,1801)))/2
 p=np.where(x<.4,.4,.6);m=.02*(1-((x-.4)/p)**2);theta=np.arctan(.04*(.4-x)/p**2)
 h=.6*(.2969*np.sqrt(x)-.126*x-.3516*x*x+.2843*x**3-.1036*x**4)
 h=np.concatenate((h,-h[::-1]));x=np.r_[x,x[::-1]];theta=np.r_[theta,theta[::-1]];m=np.r_[m,m[::-1]]
 X=start+(end-start)*(x-h*np.sin(theta))
 z=chord*(m+h*np.cos(theta))*(1-.68*l**4)+40*l**2.35+(X-65)*np.tan(np.deg2rad(2*b/900))
 return np.column_stack([X,np.full_like(X,y),z])/1000
def minimum(P):
 from scipy.spatial import cKDTree
 gaps=np.full((len(P),2),np.inf)
 for y in np.r_[503:776,775.5]:
  sec=profile(y)*1000
  tree=cKDTree(sec[:,[0,2]])
  dc,tw=shifts(y/1000,P)
  off=.04*np.clip((y-774)/126,0,1)**2.35*1000
  axis=65+1j*off
  z=axis+(np.array([74,156])+4j-axis)/((1+dc)*np.exp(1j*np.deg2rad(tw)))
  dist=tree.query(np.stack([z.real,z.imag],axis=-1))[0]*(1+dc)-[7.3,4.3]
  gaps=np.minimum(gaps,dist)
 return gaps
from pathlib import Path
from scipy.stats import qmc
from scipy.cluster.vq import kmeans2
import numpy as np, json,time,csv
from scipy.interpolate import RegularGridInterpolator
SEED=4708
weight=37.33
b=1.8;q=.5*1.204*14**2
rs=np.array([170000,210000,250000])
tabs=[np.loadtxt('polar%d.dat'%r,skiprows=12) for r in rs]
angles=np.array(sorted(set.intersection(*(set(t[:,0]) for t in tabs))))
def polar(i):
 return RegularGridInterpolator((rs,angles),np.array([np.interp(angles,t[:,0],t[:,i]) for t in tabs]),bounds_error=False,fill_value=None)
cl,cd=polar(1),polar(2)
bounds=np.array([[-9.,16.],[-3.,17.],[-1.2,1.6],[-1.4,2.4]])
cols=['chord_670_pct','chord_900_pct','washout_670_deg','washout_900_deg']
def evaluate(P,N=16):
 # Symmetric lifting line at fixed load. Reuse influence and Fourier basis across candidates.
 theta=np.arange(1,N+1)*np.pi/(2*N); y=.9*np.cos(theta)
 n=np.arange(1,2*N,2);s=np.sin(theta[:,None]*n)
 dc,tw=shifts(y,P)
 c=(.26-.07*y/.9)*(1+dc)
 wash=2*y/.9+tw
 re=c*14/1.51e-5
 induced=np.rad2deg(s*n/np.sin(theta)[:,None])
 K=4*b*s[None,:,:]/c[:,:,None]
 A=np.zeros_like(c);A[:,0]=weight/(q*np.pi*b*b)
 alpha=np.full((len(P),1),7.)
 # Newton iteration on effective angle and local XFOIL lift including polar slope.
 for _ in range(9):
  eff=alpha-wash-A@induced.T
  lift=cl((re,eff));err=np.einsum('bij,bj->bi',K,A)-lift
  slope=(cl((re,eff+.001))-cl((re,eff-.001)))/.002
  jac=K+induced[None,:,:]*slope[:,:,None];jac[:,:,0]=-slope
  dx=np.linalg.solve(jac,err[:,:,None])[:,:,0]
  alpha-=dx[:,:1];A[:,1:]-=dx[:,1:]
  if np.max(abs(err))<1e-7:break
 eff=alpha-wash-A@induced.T
 residual=abs(np.einsum('bij,bj->bi',K,A)-cl((re,eff))).max(1)
 di=q*np.pi*b*b*((A*A)@n)
 dp=q*b*integrate(np.column_stack([np.zeros(len(P)),c*cd((re,eff))*np.sin(theta)]),np.r_[0,theta],axis=1)
 ok=(residual<1e-6)&(eff.min(1)>=angles.min())&(eff.max(1)<=angles.max())&(re.min(1)>=rs[0])&(re.max(1)<=rs[-1])
 return np.column_stack([alpha[:,0],di,dp,di+dp,eff.max(1),re.min(1),re.max(1),residual,ok])
from scipy.integrate import trapezoid as integrate
