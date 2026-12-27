from pathlib import Path
import zipfile
files=[]
for pattern in ['*.md','*.py','*.png','*.csv','web','three.js','THREE-LICENSE.txt','A05.stl','A06.stl','H60.stl','*.surface','env','solve','surface','wall','pair','middle','low','mesh','pod.json','../A05/mesh.json','../A06/mesh.json','../A06/model.py','*/system/*','*/0/*','*/constant/*Properties','*/postProcessing/loads/*/*.dat','*/VTK/*/boundary/body.vtp','*/*.log']:
 files.extend(Path.cwd().glob(pattern))
out=Path('/workspace/Osprey-M46.zip')
with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED,compresslevel=4) as z:
 for p in sorted(set(files)):
  if p.is_file() and 'scratch' not in p.parts:z.write(p,p.resolve().relative_to(Path.cwd().parent))
with zipfile.ZipFile(out) as z:
 assert z.testzip()==None
 for suffix in ['body.vtp','coefficient.dat','check.log']:
  assert sum(p.endswith(suffix) for p in z.namelist())==15,suffix
 print(len(z.namelist()),out.stat().st_size)
