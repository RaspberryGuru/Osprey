"""Run the built notebook in a fresh local folder and interrupt the first mutation."""
import os, json, sys, tempfile, zipfile
from pathlib import Path
import numpy as np
cells=json.loads(Path('Osprey-M56.ipynb').read_text())['cells']
root=Path(tempfile.mkdtemp(prefix='osprey-box-'))
def launch():
    env=dict(MODE='box',ROOT=str(root),HOURS=10,CU_LIMIT=100,CU_HOUR=0,GPU=False,TRANSIENT=True)
    for i in [2,3]: exec(''.join(cells[i]['source']),env)
    return env
first=launch()
orig=first['checkpoint']
def stop(d,key,m,end):
    orig(d,key,m,end)
    if m['id']['v']!=[0.]*6 and len(m['history'])==6: raise first['Paused']('Simulated interruption')
first['checkpoint']=stop
exec(''.join(cells[4]['source']),first)
assert first['state']['pending'] and len(first['records']())==3
saved=first['state']['pending']['tasks']
env=launch()
original=env['restore']
restarts=[]
def restoring(*a):
    m=original(*a)
    restarts.append(len(m['history']))
    return m
env['restore']=restoring
exec(''.join(cells[4]['source']),env)
state=env['state']
assert 6 in restarts and state['status']=='Box pipeline complete'
assert len(state['pairs'])==3 and len(state['rounds'])==1
assert saved==state['rounds'][0]['tasks']
for group in env['ACTIVE']:
    for rank in ['top','middle','bottom']:
        assert sum(t['group']==group and t['rank']==rank for t in saved)==2
rows=env['records']()
assert len(rows)==41 and all(r['ok'] for r in rows)
assert max(abs(r['pressure_last_N']-r['pdrag']) for r in rows)<.0001
assert len([r for r in rows if r['spec']['dt']<1])==4
assert len([r for r in rows if r['spec']['n']==8])==6
assert env['campaign']()=='Box pipeline complete' and len(env['records']())==41
assert len(env['plan'](state,env['table']())['tasks'])==23
with zipfile.ZipFile(root/'box/Osprey-M56-box.zip') as z:
    assert z.testzip() is None
    assert {'design.json','geometry.html','screening-mm.stl','dashboard.html','loads.csv','search.json'}.issubset(z.namelist())
print('PASS · restart, selections, pair effects, probes, second grid, transient, archive, cached rerun, next plan',root)
