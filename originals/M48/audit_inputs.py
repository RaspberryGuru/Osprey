from pathlib import Path
import csv, hashlib
import numpy as np
from summarize import cases
from shapes import transform
import re
def xyz(f):
 raw=Path(f).read_bytes()
 m=re.search(rb'\n(\d+)\n\(',raw)
 return np.frombuffer(raw,'<f8',3*int(m[1]),m.end()).reshape(-1,3)
def digest(f):return hashlib.sha256(Path(f).read_bytes()).digest()
for key,root in [('', 'cache'),('T','cache'),('F','cacheFine')]:
 orig=xyz(root+'/constant/polyMesh/points')
 for name,c in cases.items():
  d=Path(name+key)
  if not (d/'constant').exists():continue
  for file in ['faces','owner','neighbour','boundary']:
   assert digest(d/'constant/polyMesh'/file)==digest(Path(root)/'constant/polyMesh'/file)
  a=xyz(d/'constant/polyMesh/points')
  ideal=transform(orig,c['p'])
  deviation=np.max(abs(a-ideal))
  assert deviation <1e-12
  print(d, 'maximum mesh offset mm',round(1000*np.linalg.norm(a-orig,axis=1).max(),3))
