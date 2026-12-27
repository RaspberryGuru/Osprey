from summarize import *
from evolution import evaluate,cols
from shapes import transform
from clearance import minimum
from scipy.stats import qmc
from evolution import bounds
from pathlib import Path
import numpy as np
g=data('generation1.csv')
assert len(g)==8192 and len(set(tuple(r[k] for k in cols) for r in g))==8192
keep=[r for r in g if r['eligible']=='1']
assert len(keep)==5123
print('eligible',len(keep))
for k,r in list(cases.items())[1:]:
 best=min((x for x in keep if int(x['cluster'])==int(k[1])-1),key=lambda x:float(x['wing_N']))
 assert r['index']==int(best['index'])
 assert np.allclose(r['p'],[float(best[x]) for x in cols])
 print(k,'best eligible verified',r['index'])
P=np.array([r['p'] for r in cases.values()])
a=evaluate(P,16);b=evaluate(P,24)
assert np.all(b[:,-1]==1) and abs((a[:,3]-a[0,3])-(b[:,3]-b[0,3])).max()<.001
assert np.all(minimum(P)>.5)
for name in cases:
 rows=[x for x in data('clearance.csv') if x['case']==name]
 assert min(float(r['secondary_bore_skin_mm']) for r in rows)>.5
# Test exact identity of control deformation and unchanged inboard geometry.
pts=np.random.default_rng(42).normal(size=(3000,3))*.3
assert np.array_equal(pts,transform(pts,P[0]))
for p in P[1:]:
 new=transform(pts,p)
 assert np.array_equal(pts[abs(pts[:,1])<=.503],new[abs(pts[:,1])<=.503])
 assert np.array_equal(pts[:,1],new[:,1])
for n,c in cases.items():
 for kind in ['T','F']:
  d=Path(n+kind)
  if not d.exists():continue
  assert 'Mesh OK' in (d/'check.log').read_text()
  a0=c['angle']-(.2 if kind=='F' else 0)
  axis=np.fromstring(re.search(r'dragDir \((.*?)\)',(d/'system/controlDict').read_text())[1],sep=' ')
  assert abs(np.degrees(np.arctan2(axis[2],axis[0]))-a0)<1e-6
  if Path('transient.csv').exists():
   stats=summary(n,kind)
   assert stats['window_pass'] and np.isfinite(stats['drag_N'])
   print('verified',stats['case'],stats['end'])
print('Checks passed')
