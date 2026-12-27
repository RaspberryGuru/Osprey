"""Test the notebook runner without making remote calls or simulating paid usage."""
from engine import *
import tempfile,types
from unittest.mock import patch,Mock
import engine
from contextlib import redirect_stdout

def fixtures():
    cp=Mock();cp.__version__='mock'
    rt=cp.cuda.runtime
    rt.getDeviceCount.return_value=1
    rt.runtimeGetVersion.return_value=13000
    rt.driverGetVersion.return_value=13000
    rt.getDeviceProperties.return_value=dict(name=b'NVIDIA L4',major=8,minor=9)
    rt.memGetInfo.return_value=(23*10**9,24*10**9)
    g=types.ModuleType('google');m=types.ModuleType('google.colab')
    g.colab=m;m.drive=Mock();m.runtime=Mock()
    return {'google':g,'google.colab':m,'cupy':cp}

class Sim:
    def __init__(self,cp,name):self.name=name
    def smoke(self,name):pass
    def allocate(self,g,name):self.a=np.zeros((19,3),dtype=CASES[name][2])
    def launch(self,*a):self.a.fill(0)
    def advance(self,n):
        i=int(self.a.flat[0]);self.a+=n
        h=np.tile(REF,(n,1))
        h[:,0]+=np.sin((np.arange(n)+i)/11)
        if self.name=='baseline' and i==0:
            h[[15,31]]=[[-469.43725825,-120.68180377,1.61170289],[-333.56431336,-169.03387601,2.86555648]]
        return h
    def put(self,a,x):a[:]=x
    def copy(self,a):return a
    def release(self):pass

def check():
    preflight()
    with tempfile.TemporaryDirectory() as td:
        p=Path(td)
        for dtype in (np.float32,np.float64):
            f=Fields(p/str(dtype),'a',(19,5))
            a=np.arange(95,dtype=dtype).reshape(19,5)
            f.save(a,1,[[1,0,0]],1)
            f.save(a*2,2,[[1,0,0],[2,0,0]],2)
            b=np.empty_like(a)
            assert f.restore(b)['step']==2 and np.array_equal(b,a*2)
            (f.path/'slot1.bin').write_bytes(b'truncated')
            assert f.restore(b)['step']==1 and np.array_equal(b,a)
        meter=Mock()
        meter.report.return_value="test"
        meter.remaining.return_value=130
        meter.guard.side_effect=[None,None,None,Pause('interrupt')]
        try:run_case(p/'cut','double',meter,Sim(None,'double'))
        except Pause:pass
        else:raise AssertionError
        meter.guard.side_effect=None
        run_case(p/'cut','double',meter,Sim(None,'double'))
        run_case(p/'clean','double',meter,Sim(None,'double'))
        assert load(p/'cut/result.json')['digest']==load(p/'clean/result.json')['digest']
        for mode in ['baseline','half_dt','double','grid6']:
            n=CASES[mode][1]
            h=np.random.default_rng(7).normal(size=(n,3))
            a=analyse(mode,h)
            v=np.r_[np.arange(16,n,16),n]
            np.testing.assert_allclose(a['stride16'],h[v[v>.6*n]-1].mean(0))
        print('PASS • random histories, partial blocks, FP32/64 snapshots, fallback, identical resumed output.')
    with tempfile.TemporaryDirectory() as td,patch.dict(sys.modules,fixtures()),patch.object(engine,'GPU',Sim):
        parent=Path(td)/'MyDrive/Osprey/Colab-100CU-v1'
        folder=parent/'A07-diagnostics-v2'
        prior=1.12916048445837
        store(parent/'budget.json',dict(schema=1,spent=dict(calibration=prior,resolution=0.,search=0.,validation=0.),sessions=[],adjustment=0.))
        store(parent/'experiment.json',dict(id=OLD))
        store(parent/'A07_8mm_0.055/done.json',dict(test=True))
        def fire(mode,rate=2.73,extra=0.,limit=5.):
            api=sys.modules['google.colab'];api.runtime.reset_mock()
            run(mode,rate,extra,3.,limit,time.monotonic(),td)
            if mode!='review':api.runtime.unassign.assert_called_once()
        fire('paired',limit=.15)
        assert not (folder/'baseline/result.json').exists()
        fire('paired')
        h=load(folder/'baseline/result.json')
        assert len(h['history'])==31819
        old=load(parent/'budget.json')['spent']['calibration']
        assert old>prior and old<prior+1
        sys.modules['cupy'].cuda.runtime.getDeviceProperties.return_value=dict(name=b'RTX PRO 6000',major=12,minor=0)
        fire('paired',4.)
        assert load(folder/'baseline/result.json')==h
        fire('precision');fire('mesh')
        before=(parent/'budget.json').read_bytes()
        fire('review')
        assert before==(parent/'budget.json').read_bytes()
        with zipfile.ZipFile(folder/'Osprey-A07-results.zip') as z:
            assert z.testzip() is None
            rep=json.loads(z.read('report.json'))
            assert len(rep['cases'])==4 and rep['ledger']['sessions'][-1]['finalized']
            assert all(len(z.read(k+'.csv').splitlines())==spec[1]+1 for k,spec in CASES.items())
        assert load(parent/'A07_8mm_0.055/done.json')=={'test':True}
        print('PASS • simulated stages and device switch, ledger carryover, cutoff, ZIP, reuse, release, read-only review.')
if __name__=='__main__':check()
