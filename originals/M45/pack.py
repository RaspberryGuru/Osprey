import zipfile
from pathlib import Path
def write(target,files):
 with zipfile.ZipFile('/workspace/'+target+'.zip','w',zipfile.ZIP_DEFLATED,compresslevel=3) as z:
  for f in sorted(set(files)):
   if f.is_file() and f.parts[0]!="Trial":z.write(f)
 with zipfile.ZipFile('/workspace/'+target+'.zip') as z:
  assert z.testzip() is None
  print(target,len(z.namelist()))
main=[]
for pat in ['*.md','*.py','*.stl','*.png','*.csv','env','mpi_env','mesh','wall','surface','advance','run','solve','pilot','parallel','*/system/*','*/constant/*Properties','*/postProcessing/loads/*/*.dat','*/VTK/*/boundary/body.vtp','*/*.log','Round*/0/*','Both*/0/*']:
 main.extend(Path('.').glob(pat))
write('Osprey-M45',main)
checkpoints=[Path(s) for s in ['README.md','launch.py','transient.py','parallel']]
for c in ['Round8','Both8','Round10','Both10','Round12','Both12']:
 for pat in ['check.log','system/*','constant/polyMesh/*','constant/*Properties','320/**/*']:
  checkpoints.extend(Path(c).glob(pat))
write('Osprey-M45-checkpoints',checkpoints)
