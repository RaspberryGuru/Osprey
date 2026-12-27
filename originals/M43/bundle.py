import zipfile
from pathlib import Path
out=Path('/workspace/Osprey-M43.zip')
files=set()
for pattern in ['*.py','*.csv','*.md','*.png','polar*.dat','equipment.json','env','run','mesh','solve','../A04/Belly/mesh.json','*10/system/*','*10/constant/*Properties','*10/0/*','*10/*.log','*10/postProcessing/loads/*/*.dat','Round.stl','Wing.stl','Pod.stl','Both.stl']:
 files.update(Path.cwd().glob(pattern))
with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
 for p in files:
  if p.is_file():z.write(p,p.resolve().relative_to(Path.cwd().parent))
with zipfile.ZipFile(out) as z:
 assert z.testzip() is None
 print(len(z.namelist()),out.stat().st_size)
