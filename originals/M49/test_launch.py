"""Control wiring only, no GPU claims. Exercise the same high-level calls in a disposable folder."""
import tempfile,types,json,time
from pathlib import Path
import numpy as np
from unittest.mock import patch,Mock
import launch,pilot
from ledger import load
from tests import Mock as TestBackend
class SimBackend(TestBackend):
    def __init__(self,cp):pass
    def smoke(self):pass
    def allocate(self,mask,x,z,dx,u,angle):
        self.a=np.zeros((19,8),np.float32)
        self.force=np.linalg.solve(pilot.plane_scale(angle,dx,u),np.array([9.65,38.16,-0.019]))
    def advance(self,n):return self.force
def mock_launch():
    g=types.ModuleType('google');m=types.ModuleType('google.colab')
    m.runtime=Mock();m.drive=Mock();g.colab=m
    cupy=Mock();cupy.__version__='test'
    cupy.cuda.runtime.runtimeGetVersion.return_value=12000
    cupy.cuda.runtime.driverGetVersion.return_value=12000
    rt=cupy.cuda.runtime
    rt.getDeviceCount.return_value=1
    rt.memGetInfo.return_value=(20*10**9,24*10**9)
    def gpu(name,major,minor):
        rt.getDeviceProperties.return_value=dict(name=name.encode(),major=major,minor=minor)
    gpu('NVIDIA L4',8,9)
    assert launch.device_info(cupy)['capability']=='8.9'
    with tempfile.TemporaryDirectory() as td,patch.dict('sys.modules',{'google':g,'google.colab':m,'cupy':cupy}),patch('launch.GPU',SimBackend):
        def fire(stage,prior=0,rate=10.):
            m.runtime.reset_mock()
            launch.colab_run(stage,rate,prior,3.,time.monotonic(),'dry',td)
            m.runtime.unassign.assert_called_once()
        p=Path(td)/'MyDrive/Osprey/Colab-100CU-v1'
        fire('search')
        assert not list(p.glob('*/done.json'))
        for stage,n in zip(['calibration','resolution','search','validation'],[2,6,12,14]):
            fire(stage)
            if stage=='calibration':
                saved=(p/'A07_8mm_0.055/done.json').read_bytes()
                before=(p/'budget.json').read_bytes()
                pilot.audit(p,'dry')
                assert (p/'budget.json').read_bytes()==before
                old=load(p/'budget.json')['spent'][stage]
                gpu('NVIDIA RTX PRO 6000 Blackwell Server Edition',12,0)
                fire(stage,rate=15.)
                ledger=load(p/'budget.json')
                assert ledger['spent'][stage]>old
                assert ledger['sessions'][-1]['CU_hour']==15.
                assert ledger['sessions'][-1]['runtime']['capability']=='12.0'
                assert (p/'A07_8mm_0.055/done.json').read_bytes()==saved
            elif stage=='resolution':gpu('NVIDIA H100',9,0)
            elif stage=='search':gpu('Other compatible CUDA GPU',8,0)
            assert len(list(p.glob('*/done.json')))==n
            assert len((p/'summary.csv').read_text().splitlines())==n+1
            assert load(p/'budget.json')['sessions'][-1]['finalized']
        fire('calibration')
        assert len(list(p.glob('*/done.json')))==14
        fire('resolution',94.95)
        assert load(p/'budget.json')['sessions'][-1]['finalized']
        for visible,major in [(0,8),(1,5)]:
            rt.getDeviceCount.return_value=visible
            gpu('Test device',major,0)
            try:fire('search')
            except RuntimeError as e:
                print('Expected refusal',e)
                m.runtime.unassign.assert_called_once()
            else:raise AssertionError
        cp=Mock()
        cp.cuda.runtime.memGetInfo.return_value=(2_000_000_000,24_000_000_000)
        try:pilot.GPU(cp).allocate(Mock(size=16_140_800),0,0,.008,.055,8)
        except MemoryError:pass
        else:raise AssertionError
        assert 'Completed cases' in (p/'review.html').read_text()
    print('Dry run passed. All stage transitions, output files, repeat launch, near-limit stop, GPU rejection and release requests verified with test doubles.')
mock_launch()
