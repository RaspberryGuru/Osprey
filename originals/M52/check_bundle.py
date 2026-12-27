"""Run the exact notebook via a simulated Drive with deterministic synthetic thrust-free forces."""
import io,json,sys,tempfile,types,zipfile,importlib
from pathlib import Path
from unittest.mock import patch,Mock
nb=json.load(open('Osprey-Open-Air-FP64.ipynb'))
cells=[''.join(c['source']) for c in nb['cells'] if c['cell_type']=='code']
env={}
for c in cells[:-1]:exec(c,env)
env.update(MODE='test',CU_PER_HOUR=12.35)
g=types.ModuleType('google');m=types.ModuleType('google.colab');m.drive=Mock();m.runtime=Mock();g.colab=m
cp=Mock();cp.__version__='simulated'
rt=cp.cuda.runtime;rt.getDeviceCount.return_value=1;rt.getDeviceProperties.return_value=dict(name=b'NVIDIA GPU',major=12,minor=0)
rt.memGetInfo.return_value=(95000000000,100000000000);rt.runtimeGetVersion.return_value=13000;rt.driverGetVersion.return_value=13000
with tempfile.TemporaryDirectory() as td,patch.dict(sys.modules,{'cupy':cp,'google':g,'google.colab':m}):
    orig=importlib.invalidate_caches
    def inject():
        orig()
        import launch
        for f in launch.ROOT.iterdir():
            if f.is_file():assert f.read_bytes()==Path(f.name).read_bytes()
        real=launch.run
        launch.run=lambda *args,**kw:real(*args,drive_base=td,**kw)
        launch.Ops=Mock(return_value=types.SimpleNamespace(xp=cp));launch.smoke=Mock()
        class Fake:
            def __init__(self,gs,ops,angle):
                self.steps=44000 if gs[-1].mm==6 else 88000
                self.batch=self.steps//11000;self.i=0
                self.h=launch.np.tile([9.65,38.17,.0027],(self.steps,1))
                if angle==8.:
                    self.h[:self.batch]=launch.np.loadtxt(launch.ROOT/('air2_start.csv' if self.batch==4 else 'fine_start.csv'),delimiter=',')
            def advance(self,n):
                k=self.i;self.i+=n*self.batch;return self.h[k:self.i]
        launch.Stepper=Fake
    with patch.object(importlib,'invalidate_caches',inject):exec(cells[-1],env)
    m.runtime.unassign.assert_called_once()
    q=Path(td)/'MyDrive/Osprey/Colab-100CU-v1/Open-air-FP64-v1'
    with zipfile.ZipFile(q/'Osprey-open-air-results.zip') as z:
        assert z.testzip() is None
        r=json.loads(z.read('report.json'))
        assert r['decision']['status'].startswith('CONDITIONAL') and r['ledger']['sessions'][-1]['finalized']
        assert sum(len(z.read(k+'.csv').splitlines())-1 for k in r['cases'])==264000
    print('PASS: exact test-mode cells with simulated GPU and Drive, four real meshes and 264000 synthetic rows.')
