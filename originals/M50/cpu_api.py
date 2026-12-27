"""CPU transport stub. Exercise the real batched GPU class with the shared CPU cell."""
import ctypes as c,subprocess,tempfile
from unittest.mock import Mock
from engine import *
class Array(np.ndarray):
    def get(self):return np.array(self)
    def set(self,x):self[:]=x
class Host:
    float64=np.float64
    int32=np.int32
    cuda=Mock()
    cuda.runtime.memGetInfo.return_value=(23*10**9,24*10**9)
    asarray=staticmethod(lambda *a,**kw:np.asarray(*a,**kw).view(Array))
    zeros=staticmethod(lambda *a,**kw:np.zeros(*a,**kw).view(Array))
    empty=staticmethod(lambda *a,**kw:np.empty(*a,**kw).view(Array))
    empty_like=staticmethod(np.empty_like)
    max=staticmethod(np.max)
    abs=staticmethod(np.abs)
    get_default_memory_pool=Mock()
    class RawKernel:
        def __init__(self,src,op,options):self.src=src
        def compile(self):
            with tempfile.TemporaryDirectory() as td:
                p=Path(td)/'cpu.so'
                subprocess.run(['g++','-std=c++14','-O3','-shared','-fPIC','-x','c++','-','-o',str(p)],input=self.src.encode(),check=True)
                self.tick=c.CDLL(str(p)).cpu;self.tick.restype=None
                typ=c.c_float if 'const float* a' in self.src else c.c_double
                self.tick.argtypes=[c.c_void_p]*3+[c.c_int]*3+[typ]*6+[c.c_void_p,c.c_int,c.c_int,c.c_void_p]
        def __call__(self,grid,block,args):
            self.tick(*(a.ctypes.data if isinstance(a,np.ndarray) else a for a in args))
for name in CASES:
    op=GPU(Host,name)
    op.smoke(name)
    m=np.zeros((24,14,40),np.uint8);m[10:14,:5,15:19]=1
    def test(counts):
        op.allocate((m,-.1,-.096),name)
        op.launch(0,True)
        return np.vstack([op.advance(n) for n in counts])
    np.testing.assert_allclose(test([64,11]),test([1]*75),atol=1.e-10,rtol=1.e-10)
    print('PASS',name,'smoke and 75 steps batched vs individual')
