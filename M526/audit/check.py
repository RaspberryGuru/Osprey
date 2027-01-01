"""Validate a saved results file independent of the web front end."""
import json,math,statistics,sys
from pathlib import Path
meta=json.loads((Path(__file__).resolve().parents[1]/'data/levels.json').read_text())
d=json.loads(Path(sys.argv[1]).read_text())
assert d['version']=='Osprey M5.26' and d['fixture']==meta['sha256']
assert d['levels']==meta['levels'] and d['status']=='PASS'
assert d['cap']==meta['cap'] and d['tolerance']==meta['tolerance']
assert d['checks']['rejected']==15 and d['checks']['rhsDifference']>0
assert [t['kind'] for t in d['checks']['transfers']]==['full','patch','patch','full','resident']
reps=5 if d['full'] else 1
assert len(d['rows'])==3*reps+int(d['full'])*2
n=meta['levels'][0]
for row in d['rows']:
    assert len(row['which'])==len(row['solves'])
    assert row['elapsed_ms']>0 and math.isfinite(row['elapsed_ms'])
    for run in row['solves']:
        assert run['e']<=meta['tolerance'] and run['vsFoam']<.01
        assert run['tx']=={'kind':'full','bytes':4*n}
        if d['native']:assert run['vsNative']<.001
        trace=run['trace']
        assert run['readBytes']==len(trace)*4+n*4
        prev=0
        for k,e in trace:
            assert k-prev in (1,2,4) and e>=0 and math.isfinite(e)
            prev=k
        assert prev==run['iterations']<=meta['cap'] and trace[-1][1]<=meta['tolerance']
        assert all(e>meta['tolerance'] for _,e in trace[:-1])
times=[]
for which in ([0],[1],[0,1]):
    trials=[row['elapsed_ms'] for row in d['rows'] if row['which']==which and not row['warm']]
    assert len(trials)==reps
    times.append(statistics.median(trials))
assert times==d['summary']['median_ms']
assert math.isclose(sum(times[:2])/times[2],d['summary']['throughput'])
permit=d['full'] and d['native'] and not d['hidden'] and not d['adapter']['software'] and d['adapter']['name']!='Unknown'
if d['native']:
    assert len(d['native'])==2
    for j,a in enumerate(d['native']):
        assert a['trueResidual']<=meta['tolerance'] and a['vsFoam']<.01
        assert math.isclose(statistics.median(a['samples_ms'])/times[j],d['summary']['speedups'][j])
assert d['hardware']==(('PASS' if min(d['summary']['speedups'])>=2 else 'HOLD') if permit else 'UNTESTED')
print('PASS',len(d['rows']),'trials ·',sum(len(r['solves']) for r in d['rows']),'solves · hardware',d['hardware'])
