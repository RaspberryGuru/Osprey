from zipfile import ZipFile, ZIP_DEFLATED
from pathlib import Path
from summarize import cases
with ZipFile('Osprey-G1-data.zip','w',compression=ZIP_DEFLATED,compresslevel=4) as z:
 def add(f):
  p=Path(f);assert p.is_file(),p
  z.write(p,str(p))
 for p in Path('.').iterdir():
  if p.suffix in ('.py','.csv','.json','.txt','.js','.md','.dat','.png') and p.name!='rebuild.py' or p.name in ['env','start','flow','surface','wall','fine','run','finish','template.html','screen.log','analysis.log']:add(p)
 for n in cases:
  for key in ('','F','T'):
   d=Path(n+key)
   for f in ('check.log','forces.log','postProcessing/loads/0/coefficient.dat','system/controlDict','system/fvSchemes','system/fvSolution'):add(d/f)
   if key=='T':
    add(d/'wall.log')
    add(next(d.glob('VTK/*/boundary/body.vtp')))
 for p in ('rejected/clearance.csv','rejected/selection.json'):add(p)
 for d in ('cache','cacheFine'):
  for p in Path(d).rglob('*'):
   if p.is_file():add(p)
with ZipFile('Osprey-G1-data.zip') as z:
 assert z.testzip() is None
 print(len(z.namelist()),'files verified')
