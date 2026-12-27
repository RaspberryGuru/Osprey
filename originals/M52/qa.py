"""All tests local. Synthetic arrays exercise gates only."""
from launch import *
from pulse import sphere
import types
from unittest.mock import patch,Mock
from contextlib import redirect_stdout

def coupled():
    ops=Ops();smoke(ops)
    with tempfile.TemporaryDirectory() as td:
        root=Path(td)
        s=Stepper(sphere(),ops,angle=0)
        h=np.empty((80,3));h[:20]=s.advance(10)
        assert np.max(abs(h[:20,1]))<1.e-10 and h[0,0]>0
        f=Resume(root,'tiny');f.save(s,10,h,1.)
        h[20:40]=s.advance(10);f.save(s,20,h,2.)
        h[40:]=s.advance(20)
        for step in (20,10):
            if step==10:(root/'state-1.bin').write_bytes(b'damage')
            b=Stepper(sphere(),ops,angle=0)
            j=np.zeros_like(h)
            k,_=f.restore(b,j)
            assert k==step
            j[k*2:]=b.advance(40-k)
            np.testing.assert_array_equal(j,h)
        print('PASS: coupled restart, checksum fallback and force symmetry')
    # A malformed or purely uniform transfer operator must fail this pulse check.
    gs=tiny();s=Stepper(gs,ops,angle=0,speed=0)
    g=gs[-1];x,y,z=g.dim
    a=g.a.reshape(19,z,y,x)
    a[0,11,6,27]=.0001
    s.advance(28)
    assert np.max(abs(gs[0].a[:,gs[0].active]))>1.e-12
    print('PASS: nonuniform perturbation reached outer grid')
def synthetic(name):
    r=REF[JOBS[name][-1]]
    return np.tile([r[k] for k in ['D','L','Cm']],(44000 if JOBS[name][1]==6 else 88000,1))
def scenarios():
    rows={k:metrics(k,synthetic(k)) for k in JOBS}
    assert decision(rows)['status'].startswith('CONDITIONAL')
    for i in JOBS:
        r=dict(rows);r.pop(i);assert decision(r)['status']=='HOLD'
    a=synthetic('fine')
    a[::2,1]+=5.;a[1::2,1]-=5.
    assert not metrics('fine',a)['passed']
    a=synthetic('air3');a[:,0]+=.45
    assert 'domain sensitivity' in decision(dict(rows,air3=metrics('air3',a)))['reasons']
    print('PASS: missing case, alternating load and domain gates')
def fake(name,ops,meter,folder,device):
    return finish(folder,name,synthetic(name),dict(elapsed_s=2))
def hosted():
    import launch
    cp=Mock();cp.__version__='test'
    rt=cp.cuda.runtime;rt.getDeviceCount.return_value=1
    rt.getDeviceProperties.return_value=dict(name=b'G4',major=12,minor=0)
    rt.memGetInfo.return_value=(95*10**9,100*10**9)
    rt.runtimeGetVersion.return_value=13000;rt.driverGetVersion.return_value=13000
    cp.get_default_memory_pool.return_value=Mock()
    g=types.ModuleType('google');m=types.ModuleType('google.colab')
    g.colab=m;m.drive=Mock();m.runtime=Mock()
    with tempfile.TemporaryDirectory() as td,patch.dict(sys.modules,{'cupy':cp,'google':g,'google.colab':m}),patch.object(launch,'Ops',Mock()),patch.object(launch,'smoke',Mock()),patch.object(launch,'solve',fake):
        parent=Path(td)/'MyDrive/Osprey/Colab-100CU-v1'
        folder=parent/'Open-air-FP64-v1'
        store(parent/'budget.json',dict(schema=1,spent=dict(calibration=2.75,resolution=1.68,search=0.,validation=0.),adjustment=0.,sessions=[]))
        store(parent/'experiment.json',dict(id=OLD))
        def fire(mode='test',limit=10):
            m.runtime.reset_mock()
            with redirect_stdout(io.StringIO()):launch.run(mode,12.35,6.25,3,limit,time.monotonic(),td)
            if mode!='review':m.runtime.unassign.assert_called_once()
        try:fire(limit=1)
        except ValueError as exc:assert 'Insufficient' in str(exc)
        else:raise AssertionError('Expected low session budget to stop before mount')
        m.runtime.unassign.assert_not_called()
        assert not list(folder.glob('*.npz'))
        fire('domain');assert len(list(folder.glob('*.npz')))==2
        saved=(folder/'air2.npz').read_bytes()
        fire();assert len(list(folder.glob('*.npz')))==4
        assert saved==(folder/'air2.npz').read_bytes()
        with zipfile.ZipFile(folder/'Osprey-open-air-results.zip') as z:
            assert z.testzip() is None
            j=json.loads(z.read('report.json'))
            assert j['ledger']['sessions'][-1]['finalized']
            assert len(z.read('fine.csv').splitlines())==88001
        before=(parent/'budget.json').read_bytes()
        fire('review');m.runtime.unassign.assert_not_called();assert before==(parent/'budget.json').read_bytes()
        print('PASS: simulated Colab stages, cutoff, verified reuse, ZIP, ledger, release and read-only review')
if __name__=='__main__':coupled();scenarios();hosted()
