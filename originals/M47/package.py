from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import csv
cases=[r['case'] for f in ['forces.csv','local.csv'] for r in csv.DictReader(open(f))]
assert len(set(cases))==18
with ZipFile('Osprey-M47.zip','w',compression=ZIP_DEFLATED,compresslevel=5) as z:
 def add(p):
  p=Path(p);assert p.is_file(),p
  z.write(p,str(p))
 for p in Path('.').iterdir():
  if p.is_file() and not p.is_symlink() and (p.suffix in {'.py','.stl','.md','.csv','.surface','.txt','.js','.json','.png'} or p.name in {'env','mesh','dual','rootcase','solve','surface','wall','web','run_analysis'}):
   add(p)
 for d in cases:
  for pattern in ['forces.log','check.log','wall.log','postProcessing/loads/*/coefficient.dat','VTK/*/boundary/body.vtp']:
   files=list(Path(d).glob(pattern));assert len(files)==1,(d,pattern)
   add(files[0])
  for f in Path(d).glob('mesh.log'):add(f)
with ZipFile('Osprey-M47.zip') as z:assert z.testzip() is None
