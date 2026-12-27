from grid import *
import ctypes as ct,subprocess,tempfile,time,hashlib,json
class Ops:
 def __init__(self,cp=None):
    self.xp=np if cp is None else cp
    if cp is None:
        with tempfile.TemporaryDirectory() as d:
            f=d+'/case.so'
            subprocess.run(['g++','-std=c++17','-O3','-shared','-fPIC','-x','c++',str(ROOT/'air.cu'),'-o',f],check=True)
            self.lib=ct.CDLL(f)
            for name in ['init','flow','exchange']:getattr(self.lib,name).restype=None
    else:
        self.lib=cp.RawModule(code=(ROOT/'air.cu').read_text(),options=('--std=c++17',))
        self.fn={name:self.lib.get_function(name) for name in ('init','flow','exchange')}
 def __call__(self,func,n,*args):
    if not n:return
    if self.xp is np:
        val=lambda a:ct.c_void_p(a.ctypes.data) if isinstance(a,np.ndarray) else ct.c_int(int(a)) if isinstance(a,(int,np.integer)) else ct.c_double(float(a))
        getattr(self.lib,func)(ct.c_int(n),*map(val,args))
    else:
        val=lambda a:np.int32(a) if isinstance(a,(int,np.integer)) else np.float64(a) if isinstance(a,(float,np.floating)) else a
        self.fn[func](((int(n)+127)//128,),(128,),(np.int32(n),*map(val,args)))
def host(a):return a if isinstance(a,np.ndarray) else a.get()
def plan(gs):
    # Active parent cells, including two restricted layers, are the minimal restart state.
    for g in gs:
        g.live=np.concatenate((g.active,g.transfer))
        g.work=np.concatenate((g.active,g.predict))
        assert len(g.live) and len(g.work)
    return dict(vram_GB=round(sum(g.n*308+g.q.nbytes+8*len(g.live)+4*len(g.ghost) for g in gs)/1e9+1.6,2),
            snapshot_GB=round(sum(len(g.live)*152 for g in gs)/1e9,3),
            grids=[dict(mm=g.mm,bounds_mm=[g.lo.tolist(),g.hi.tolist()],shape_xyz=g.dim.tolist(),active=len(g.active),ghost=len(g.ghost),restricted=len(g.transfer),wall=len(g.wall),solids=len(g.solid)) for g in gs])
class Stepper:
 def __init__(self,gs,ops,coarse=11000,angle=8.,speed=14.):
    self.gs=gs;self.ops=ops;xp=self.xp=ops.xp
    a=np.deg2rad(angle);c=np.cos(a);s=np.sin(a)
    self.u=speed/(coarse*gs[0].dx)
    self.steps=coarse*2**(len(gs)-1)
    self.batch=2**(len(gs)-1)
    self.bad=xp.zeros(1,np.int32);self.out=xp.zeros((64,3),np.float64)
    for i,g in enumerate(gs):
        g.tau=.5+3*1.51e-5/(g.dx*g.dx*coarse*2**i)
        g.a=xp.empty((19,g.n),np.float64);g.b=xp.empty_like(g.a)
        g.ids=xp.asarray(g.live)
        g.list=xp.asarray(g.work)
        g.up=xp.asarray(g.ghost);g.down=xp.asarray(g.transfer)
        tag=np.zeros(g.n,np.int32)
        tag[g.solid]=-1;tag[g.wall]=np.arange(1,len(g.wall)+1,dtype=np.int32)
        g.tag=xp.asarray(tag);g.links=xp.asarray(g.q)
        g.fixed=(g.tag,g.links,*g.dim,g.dx,g.origin[0],g.origin[2],self.u*c,self.u*s,g.tau,int(i==0),int(bool(len(g.wall))))
        ops('init',g.n,g.a,self.u*c,self.u*s)
        if len(g.solid):
            ids=xp.asarray(g.solid);g.a[:,ids]=0.;g.b[:,ids]=0.
    scale=2*1.204*(self.steps*gs[-1].dx)**2*gs[-1].dx**2
    self.scale=scale*np.array([[c,s,0],[-s,c,0],[0,0,1/(47.78676*.226815)]])
 def exchange(self,i,down,mid):
    g,f=self.gs[i:i+2]
    ls=g.down if down else f.up
    args=(*g.dim,*f.dim,*f.off,int(down),int(mid))
    ratio=.5*(f.tau-1)/(g.tau-1)
    if down:self.ops('exchange',len(ls),ls,f.a,f.a,g.b,*args,1./ratio)
    else:self.ops('exchange',len(ls),ls,g.a,g.b,f.a,*args,ratio)
 def step(self,i,t):
    g=self.gs[i]
    self.ops('flow',len(g.list),g.list,g.a,g.b,*g.fixed,self.out[t],self.bad)
    if i+1<len(self.gs):
        self.exchange(i,False,False)
        self.step(i+1,t)
        self.exchange(i,False,True)
        self.step(i+1,t+2**(len(self.gs)-2-i))
        self.exchange(i,True,False)
    g.a,g.b=g.b,g.a
 def advance(self,n):
    assert 0<n*self.batch<=64
    self.out.fill(0.)
    for j in range(n):self.step(0,j*self.batch)
    h=host(self.out[:n*self.batch])@self.scale.T
    if int(self.bad.item()) or not np.isfinite(h).all():raise FloatingPointError('Unstable density or velocity. Hold search.')
    return h
 def blocks(self):
    for g in self.gs:
        for i in range(0,len(g.live),262144):
            yield g,g.ids[i:i+262144]
def tiny():
    gs=[Grid(24,(-480,480,0,576,-384,384)),Grid(12,(-192,192,0,288,-144,144))]
    f=gs[1];f.mask[:2]=False;f.mask[-2:]=False;f.mask[:,-2:]=False;f.mask[:,:,:2]=False;f.mask[:,:,-2:]=False
    interfaces(gs);plan(gs);return gs
def smoke(ops):
    gs=tiny();s=Stepper(gs,ops)
    refs=[host(g.a[:,0]).copy() for g in gs]
    assert not s.advance(10).any()
    for g,r in zip(gs,refs):
        err=abs(host(g.a[:,g.ids])-r[:,None]).max()
        if not err<1e-11:raise ValueError(('uniform flow drift',err))
    print('Two-level FP64 free-stream test passed.')
if __name__=='__main__':smoke(Ops())
