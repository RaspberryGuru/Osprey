"""Exercise the read-only notebook path with simulated Drive and deliberately drifting forces."""
import os, tempfile, sys, json, types, hashlib
from pathlib import Path
from unittest.mock import Mock,patch
import pilot
def test_review():
    scope={}
    for c in json.load(open('Osprey-100CU.ipynb'))['cells']:
        t=''.join(c['source'])
        if c['cell_type']!='code':continue
        if '4 · Run' in t:break
        exec(t,scope)
    identity=scope['_osprey_id']
    assert identity=='bd98bc8f9f1fa70505a85431cc19e7c07462dc3b76019ca9e1d73a2da60d9ece'
    assert all(Path(k).read_text()==v for k,v in scope['_osprey_code'].items())
    with tempfile.TemporaryDirectory() as td:
        p=Path(td)/'MyDrive/Osprey/Colab-100CU-v1'
        pilot.store(p/'experiment.json',dict(id=identity))
        refs=pilot.load('controls.json')
        for name in pilot.CONTROL:
            j=pilot.job(name)
            r=refs[name]
            key=pilot.key_of([j,r,identity,pilot.condition(*j[1:])[0]])
            h=[[i/20,15 if i<=16 else 21,14,-.1] for i in range(1,21)]
            pilot.store(p/pilot.tag(j)/'done.json',dict(case=pilot.tag(j),name=name,design=r,
                    key=key,history=h,elapsed_s=500,**pilot.summarize(h)))
        def state():return {f:f.read_bytes() for f in p.rglob('*') if f.is_file()}
        prev=state()
        g=types.ModuleType('google');m=types.ModuleType('google.colab')
        g.colab=m;m.drive=Mock()
        scope['STAGE']='audit'
        with patch.dict(sys.modules,{'google':g,'google.colab':m}):
            exec(t.replace('/content/drive',td),scope)
            m.drive.mount.assert_called_once()
        assert state()==prev
        rows=pilot.results(p)
        assert all(r['driftD']==6 and not r['stable'] for r in rows)
        assert pilot.gates(refs,rows)['search']=='blocked by calibration discrepancy'
    print('PASS: simulated Drive, original experiment ID, both drift checks, blocked search and no file changes.')
if __name__=='__main__':test_review()
