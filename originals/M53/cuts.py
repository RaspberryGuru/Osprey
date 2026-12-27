import numpy as np
from pathlib import Path
with np.load(Path(__file__).parent/'surface.npz') as f:T=f['xyz'].astype(float)[f['faces']]*1000
def section(y):
    p=T[(T[:,:,1].min(1)<=y)&(T[:,:,1].max(1)>y)]
    a=p;b=np.roll(p,-1,axis=1)
    k=(a[:,:,1]<=y)!=(b[:,:,1]<=y)
    a,b=a[k],b[k]
    pts=(a+(b-a)*((y-a[:,1])/(b[:,1]-a[:,1]))[:,None])[:,[0,2]].reshape(-1,2,2)
    return pts
def cuts(seg,dx,shift=0):
    # Integer endpoints are cell centres in the section plane
    p=seg/dx-.5-np.array([0.,shift])
    for cx,cz in [(1,0),(0,1),(1,1),(1,-1)]:
        v=cx*p[:,:,1]-cz*p[:,:,0]
        lines=np.arange(int(np.floor(v.min())),int(np.ceil(v.max()))+1)
        lo,hi=v.min(1),v.max(1)
        i,j=np.where((lo[None,:]<=lines[:,None])&(hi[None,:]>lines[:,None]))
        f=(lines[i]-v[j,0])/(v[j,1]-v[j,0])
        hits=p[j,0]+(p[j,1]-p[j,0])*f[:,None]
        h=hits[:,0 if cx else 1]
        z=np.floor(h).astype(int)
        x,y=(z,lines[i]+cz*z) if cx else (-lines[i],z)
        yield cx,cz,x,y,h-z
def native(y):
    assert 310<=y<=774
    # A07/model.py, outboard where k=l=0, frame shifted upward by 60 mm
    chord=260-70*y/900
    u=np.linspace(0,np.pi,1537)
    x=(1-np.cos(np.r_[u,u[-2:0:-1]]))*.5
    p=np.where(x<.4,.4,.6)
    m=.02*(1-((x-.4)/p)**2)
    theta=np.arctan(.04*(.4-x)/p**2)
    h=np.sign(np.sin(np.r_[u,-u[-2:0:-1]]))*.6*(.2969*np.sqrt(x)-.126*x-.3516*x*x+.2843*x**3-.1036*x**4)
    X=65-chord/4+chord*(x-h*np.sin(theta))
    z=chord*(m+h*np.cos(theta))+(X-65)*np.tan(np.deg2rad(2*y/900))
    a=np.column_stack([X,z])
    return np.stack([a,np.roll(a,-1,axis=0)],axis=1)
