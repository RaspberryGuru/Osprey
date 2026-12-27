"""Cell-centred grids, origin on the lower corner of the first cell. XYZ in metres."""
import numpy as np
from pathlib import Path
from scipy.ndimage import maximum_filter,minimum_filter
ROOT=Path(__file__).resolve().parent
E=np.array([[0,0,0],[1,0,0],[-1,0,0],[0,1,0],[0,-1,0],[0,0,1],[0,0,-1],[1,1,0],[-1,-1,0],[1,-1,0],[-1,1,0],[1,0,1],[-1,0,-1],[1,0,-1],[-1,0,1],[0,1,1],[0,-1,-1],[0,1,-1],[0,-1,1]],int)
# Boxes in integer mm. All multilevel interfaces lie on parent cell faces.
BOXES=[
 (-600,432,0,192,-276,132),  # pod, saddle, root fairing
 (-96,324,0,972,-84,120),    # wing
 (-108,324,684,972,-108,132), # additional tip halo
 (-324,612,264,552,-108,132), # booms, motors, aft crossmember
 (264,972,0,408,-120,204)]   # spine-free rear frame, fins and horizontal tail
class Grid:
 def __init__(self,mm,b):
    self.mm=mm;self.dx=mm*.001
    self.lo=np.array(b[::2]);self.hi=np.array(b[1::2])
    assert np.all((self.hi-self.lo)%mm==0)
    self.dim=(self.hi-self.lo)//mm
    self.shape=tuple(map(int,self.dim[::-1]));self.n=int(np.prod(self.dim))
    assert 19*self.n<2**31
    self.mask=np.ones(self.shape,bool)
    self.origin=self.lo*.001+np.array([.000000089,0.,.000000043])
    self.ghost=np.empty(0,np.int32);self.transfer=np.empty(0,np.int32)
    self.solid=np.empty(0,np.int32);self.wall=np.empty(0,np.int32)
    self.q=np.empty((0,19),float)
    self.active=np.empty(0,np.int32)
def levels(factor,mm):
    assert factor in [1,2,3] and mm in [3,6]
    # Anchor grids in space. Rounding to a multiple of 24 mm preserves fine placement.
    a,b,c,d={1:(1200,2016,1560,816),2:(2400,4032,3120,1632),3:(3600,6048,4680,2448)}[factor]
    gs=[Grid(24,(-a,b,0,c,-d,d)),Grid(12,(-960,1536,0,1320,-672,576)),
        Grid(6,(-744,1200,0,1092,-408,312))]
    if mm==3:
        g=Grid(3,(-600,972,0,972,-276,204));gs.append(g)
        g.mask.fill(False)
        for box in BOXES:
            lo=(np.array(box[::2])-g.lo)//3;hi=(np.array(box[1::2])-g.lo)//3
            g.mask[tuple(slice(a,b) for a,b in zip(lo[::-1],hi[::-1]))]=True
    # Two fine cells of halo outside each active region. No halo on symmetry plane.
    for i in range(1,len(gs)):
        m=gs[i];pad=m.mm*2
        g=Grid(m.mm,tuple(np.column_stack((m.lo-[pad,0,pad],m.hi+pad)).reshape(-1)))
        g.mask[:]=False
        g.mask[2:-2,:-2,2:-2]=m.mask
        gs[i]=g
    return gs
def idx(m):return np.flatnonzero(m).astype(np.int32)
def interfaces(gs):
    for parent,g in zip(gs,gs[1:]):
        assert g.mm*2==parent.mm and np.all((g.lo-parent.lo)%parent.mm==0)
        offset=(g.lo-parent.lo)//parent.mm
        assert offset[1]==0 and min(offset[0],offset[2])>=4 and min(parent.dim-offset-g.dim//2)>=4
        g.off=offset
        block=g.mask[::2,::2,::2]
        assert all(np.array_equal(block,g.mask[z::2,y::2,x::2]) for z,y,x in np.ndindex(2,2,2))
        covered=np.zeros_like(parent.mask)
        covered[tuple(slice(a,a+b) for a,b in zip(offset[::-1],block.shape))]=block
        # Solve covered parent cells only along the overlap. Skip the deep interior.
        rim=covered & ~minimum_filter(covered,size=5,mode='nearest')
        parent.transfer=idx(rim)
        parent.mask[covered]=False
        # Parent values within rim are renewed after both child steps. Only outer layer of parent
        # outside the covered volume needs its provisional solution. See transfer in solver.
        parent.predict=idx(covered & ~minimum_filter(covered,size=3,mode='nearest'))
        g.ghost=idx(~g.mask & maximum_filter(g.mask,size=3,mode='nearest'))
    for g in gs:
        if not g.mask.all():g.active=idx(g.mask)
        if not hasattr(g,'predict'):g.predict=np.empty(0,np.int32)
def hits(tri,e):
    # Project triangles onto a sheared integer lattice, then intersect all parallel links.
    k=int(np.flatnonzero(e)[0]);axes=[i for i in range(3) if i!=k]
    a=tri[:,:,axes]-tri[:,:,k,None]*e[axes]
    lo=np.ceil(a.min(1)).astype(int);hi=np.floor(a.max(1)).astype(int)
    w,h=(hi-lo+1).T
    count=w*h;t=np.repeat(np.arange(len(w)),count)
    off=np.arange(len(t))-np.repeat(count.cumsum()-count,count)
    x=lo[t,0]+off%w[t];y=lo[t,1]+off//w[t]
    o,b,c=a[t].transpose(1,0,2);b=b-o;c=c-o
    rx=x-o[:,0];ry=y-o[:,1]
    det=b[:,0]*c[:,1]-b[:,1]*c[:,0]
    with np.errstate(divide='ignore',invalid='ignore'):
        u=(rx*c[:,1]-ry*c[:,0])/det;v=(ry*b[:,0]-rx*b[:,1])/det
        ok=(abs(det)>1.e-14)&(u>=0)&(v>=0)&(u+v<=1.)
    a,b,c=tri[t[ok],:,k].T
    d=a+u[ok]*(b-a)+v[ok]*(c-a)
    i=np.floor(d).astype(int)
    p=np.zeros((len(i),3),int)
    p[:,k]=i;p[:,axes[0]]=x[ok]+i*e[axes[0]];p[:,axes[1]]=y[ok]+i*e[axes[1]]
    return p,d-i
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


def body(g,design=None):
    with np.load(ROOT/'surface.npz') as s:
        xyz=s['xyz'].astype(float)
        if design is not None:xyz=transform(xyz,design)
        tri=((xyz-g.origin)/g.dx-.5)[s['faces']]
    p,d=hits(tri,E[5]);p=p[p[:,1]>=0]
    assert np.all((p>=0)&(p<g.dim-1))
    solid=np.zeros(g.shape,np.uint8)
    np.bitwise_xor.at(solid,(p[:,2]+1,p[:,1],p[:,0]),1)
    np.bitwise_xor.accumulate(solid,axis=0,out=solid)
    assert not solid[-1].any() and .012<solid.sum()*g.dx**3<.017
    assert not np.any(solid & ~minimum_filter(g.mask,size=13,mode='nearest')), 'surface too close to refinement interface'
    g.solid=idx(solid)
    fluid=(solid==0)&(maximum_filter(solid,size=3)!=0)
    g.wall=idx(fluid)
    mapping=np.full(g.n,-1,np.int32);mapping[g.wall]=np.arange(len(g.wall),dtype=np.int32)
    q=np.ones((len(g.wall),19))*2
    X,Y,Z=g.dim;stride=np.array([1,X,X*Y])
    for i in range(1,19,2):
        e=E[i];p,d=hits(tri,e)
        ok=(p[:,1]>=0)&(p[:,1]+e[1]>=0)
        a=p[ok]@stride;b=a+e@stride
        assert np.all((a>=0)&(a<g.n)&(b>=0)&(b<g.n))
        for j,src,dst,dis in [(i,b,a,1-d[ok]),(i+1,a,b,d[ok])]:
            use=(solid.flat[src]==0)&(solid.flat[dst]==1)
            ids=mapping[src[use]];assert np.all(ids>=0)
            np.minimum.at(q[:,j],ids,dis[use])
    # Across the symmetry plane use the same x,z cut at the first y plane.
    xyz=np.array(np.unravel_index(g.wall,g.shape))[::-1].T
    for i,e in enumerate(E[1:],1):
        nb=xyz-e;mirror=nb[:,1]<0;nb[mirror,1]=0
        cut=solid.flat[nb@stride]!=0
        if mirror.any():
            axial=np.flatnonzero((E==e*[1,0,1]).all(1))[0]
            q[mirror,i]=q[mirror,axial]
        if np.any(q[cut,i]>1):raise ValueError(('unmatched links',i,int((q[cut,i]>1).sum())))
        q[~cut,i]=0.
    g.q=q;print('wall',g.mm,len(g.solid),len(g.wall),np.count_nonzero(q),flush=True)
if __name__=='__main__':
 for mm in (6,3):
    gs=levels(2,mm);body(gs[-1]);interfaces(gs)
    for g in gs:print(g.mm,g.dim,g.n,len(g.active),len(g.transfer),len(g.predict),len(g.ghost))
