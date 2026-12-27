from pathlib import Path
import zipfile
files=set()
for pattern in ['*.py','*.csv','*.md','*.png','polar*.dat','equipment.json','env','solve','mesh','restart','batch','grid','wall','walls','higher','extend','finer','settle','surface','surfaces','*.surface','../A04/Belly/mesh.json','Round.stl','Both.stl','Mid.stl']:
 files.update(Path.cwd().glob(pattern))
for case in Path.cwd().rglob('forces.log'):
 for p in ['VTK/*/boundary/body.vtp','*.log','system/*','0/*','constant/*Properties','postProcessing/loads/*/*.dat']:
  files.update(case.parent.glob(p))
out=Path('/workspace/Osprey-M44.zip')
with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
 for p in files:
  if p.is_file():z.write(p,p.resolve().relative_to(Path.cwd().parent))
with zipfile.ZipFile(out) as z:
 assert z.testzip() is None
 print(len(z.namelist()),out.stat().st_size)
