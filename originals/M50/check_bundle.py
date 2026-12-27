"""Execute the exact notebook cells in paired mode with synthetic Colab and force data."""
import json,sys,tempfile,zipfile
from pathlib import Path
from unittest.mock import patch
from checks import fixtures,Sim
cells=[c for c in json.load(open('Osprey-A07-Colab.ipynb'))['cells'] if c['cell_type']=='code']
env={}
for c in cells[:2]:exec(''.join(c['source']),env)
env.update(MODE='paired',CU_PER_HOUR=2.73)
for name in ('engine.py','ledger.py','lbm.cu','a07_8.npz','a07_6.npz'):
    assert (env['_dir']/name).read_bytes()==Path(name).read_bytes()
with tempfile.TemporaryDirectory() as td,patch.dict(sys.modules,fixtures()):
    orig=env['importlib'].invalidate_caches
    def inject():
        orig()
        import engine
        engine.GPU=Sim
        real=engine.run
        engine.run=lambda *args:real(*args,drive_base=td)
    with patch.object(env['importlib'],'invalidate_caches',inject):
        exec(''.join(cells[-1]['source']),env)
    api=sys.modules['google.colab']
    api.runtime.unassign.assert_called_once()
    p=Path(td)/'MyDrive/Osprey/Colab-100CU-v1/A07-diagnostics-v2'
    with zipfile.ZipFile(p/'Osprey-A07-results.zip') as z:
        report=json.loads(z.read('report.json'))
        assert len(report['cases'])==2 and report['ledger']['adjustment']==1.13
        assert report['ledger']['sessions'][-1]['finalized']
        assert report['comparisons']['half_dt']['consistent']
        assert len(z.read('half_dt.csv').splitlines())==63639
    print('PASS • self-contained paired notebook, simulated Colab, 95,457 force rows, final ledger and output bundle.')
