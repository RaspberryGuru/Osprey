from pathlib import Path
import numpy as np, json,csv
def rows(n):return list(csv.DictReader(open('../M48/'+n+'.csv')))
v=np.fromfile('../M47/A07.stl',offset=84,dtype='3f4,(3,3)f4,u2')['f1']
xyz,idx=np.unique(v.reshape(-1,3),axis=0,return_inverse=True)
assert len(xyz)<65536
np.savez_compressed('surface.npz',xyz=xyz,faces=idx.reshape(-1,3).astype(np.uint16))
s=json.load(open('../M48/selection.json'))
d=dict(A07=dict(p=[0]*4,angle=8.),C2=s['C2'])
for k in ('A07','C2'):
 t=next(r for r in rows('transient') if r['name']==('B' if k=='A07' else k))
 d[k].update(L=float(t['lift_N']),D=float(t['drag_N']),Cm=float(t['Cm']))
Path('controls.json').write_text(json.dumps(d,indent=2))
