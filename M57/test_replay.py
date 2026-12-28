"""Offline regression, without the solver or a GPU. Run from M57."""
from pathlib import Path
import json
import tempfile
import zipfile
import numpy as np
cells=json.loads(Path('Osprey-Vela-GPU.ipynb').read_text())['cells']
def source(i):return ''.join(cells[i]['source'])
def test(root):
    ns={}
    exec(source(1).split('check(platform.system')[0],ns)
    ns.update(CACHE=root,ROOT=root,WORK=root,M56_PATH=str(root/'flight'),arch=80,driver='offline',name='offline',INPUT_MODE='auto')
    exec(source(2),ns)
    exec(source(3),ns)
    plan=ns['plan']
    assert len(plan)==14
    assert {c['id'][:7] for c in plan}==set('622e896 e0647ff ca19401 721feb0 834c118 92bd402 7604cc2 ce1a3c0 0c190c9 8175c2e df7be2f 798e8d4 d5e972e e8861e2'.split())
    def local(urls,digest):
        target=root/digest
        target.write_bytes(b''.join((Path('../colab')/u.split('/')[-1]).read_bytes() for u in urls))
        assert ns['filehash'](target)==digest
        return target
    ns['fetch']=local
    for c in [plan[1],plan[3],plan[-1]]:
        d=root/c['id']
        ns['prepare'](d,c,80)
        assert 'endTime 80;' in (d/'system/controlDict').read_text()
        assert ns['filehash'](d/'constant/polyMesh/points')!=ns['filehash'](ns['template'](c['n'])/'constant/polyMesh/points')
    flight=root/'flight'
    (flight/'cases').mkdir(parents=True)
    path=flight/'search.json'
    ns['write'](path,dict(rounds=[dict(finalists=[dict(v=plan[1]['v'],fine=dict(gain=.0027))])],pending={'mock':True}))
    rows=[]
    for case in plan:
        D,L,Cm=case['ref']
        s=dict(version=1,mode='flight',v=case['v'],n=case['n'],alpha=case['alpha'],e=case['e'],steps=160,dt=1)
        ns['write'](flight/'cases'/(case['id']+'.json'),dict(spec=s,D=D,L=L,Cm=Cm,ok=True))
        history=np.column_stack([np.arange(1,161),np.tile([D,L,Cm],(160,1))])
        txt='sum local = 1e-7, global = 0\n'*160
        row=ns['assess'](case,history,txt)
        row.update(wall_s=30,solver_s=28)
        rows.append(row)
        ns['write'](root/(case['id']+'.json'),row)
        with zipfile.ZipFile(root/(case['id']+'.zip'),'w') as z:
            z.writestr('solver.log','offline')
            z.writestr('loads.csv','offline')
    ns['INPUT_MODE']='require Drive results'
    refs,where=ns['select']()
    assert 'round 1' in where and ns['make_plan'](refs)==plan
    p=root/'results.zip'
    with zipfile.ZipFile(p,'w') as z:
        for f in flight.rglob('*.json'):z.write(f,'report/'+str(f.relative_to(flight)))
    ns['M56_PATH']=str(p)
    assert ns['make_plan'](ns['select']()[0])==plan
    # The active process overwrites its log at iteration 81. Use only
    # complete force triples and retain the verified first block on restart.
    def sample(i):
        return (f'Time = {i}\n\nforceCoeffs loads execute:\n'
                ' Cd : 0.1 (pressure: 0.09 viscous: 0.01)\n'
                ' Cl : 0.8 (pressure: 0.7 viscous: 0.1)\n'
                ' CmPitch : -0.001 (pressure: -0.001 viscous: 0)\n')
    trace=ns['progress_trace']
    assert len(trace(sample(1)+sample(2)[:-2],0))==1
    assert not trace(sample(81),0)
    assert np.allclose(trace(sample(81),80)[0],[81,4.778676,38.229408,-.001])
    output=[]
    completed=[]
    ui=ns['LiveProgress'](plan,'M5.6 round 2 · /offline',completed,'Offline fixture')
    ui.rich=True
    ui.output=output.append
    ui.begin(plan[0])
    p=root/'live.log'
    p.write_text(''.join(sample(j) for j in range(1,81)))
    ui.tick(p,0)
    p.write_text('Time = 81\n')
    ui.tick(p,80)
    assert len(ui.samples)==80
    p.write_text(sample(81)+'Time = 82\n')
    ui.tick(p,80)
    assert '81 / 160' in output[-1] and 'provisional' in output[-1]
    completed.append(rows[0])
    ui.finish_case(rows[0],False)
    assert '1 / 14' in output[-1] and '160 / 160' in output[-1]
    ui.begin(plan[1])
    assert '0 / 160' in output[-1]
    completed.append(rows[1])
    ui.finish_case(rows[1],True)
    assert 'Restored' in output[-1] and 'ETA pending' in output[-1]
    completed.append(rows[2])
    ui.begin(plan[3])
    assert 'About ' in output[-1]
    completed.extend(rows[3:])
    ui.final=ns['summarize'](completed)
    ui.show('Complete')
    assert '14 / 14' in output[-1] and 'Projected' in output[-1]
    tests=ns['compare'](rows)
    assert len(tests)==10 and all(i['ok'] for i in tests)
    assert 'PRELIMINARY' in ns['summarize'](rows[:4])['status']
    assert 'REVIEW' in ns['report'](root,rows,'fixture')['status']
    # Run the report bundle routine in an isolated output subdirectory.
    ns['WORK']=root/'tmp'
    ns['WORK'].mkdir()
    ns['bundle'](root,rows)
    with zipfile.ZipFile(root/'Osprey-Vela-report.zip') as z:assert z.testzip() is None
    rows[-1]['mean'][2]+=.02
    assert 'HOLD' in ns['summarize'](rows)['status']
    try:ns['assess'](case,history,'')
    except RuntimeError:pass
    else:raise AssertionError('Missing diagnostics accepted')
    print('Passed · flight folder, nested ZIP, meshes, 14 cases, live display and restart, math, HOLD and ZIP checks')
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as d:test(Path(d))
