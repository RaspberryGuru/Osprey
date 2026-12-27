from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
D=Path
with ZipFile('/workspace/Osprey-CFD.zip','w',ZIP_DEFLATED,compresslevel=5) as z:
 for pattern in ['*.py','*.md','*.csv','*.png','*.stl','pressure.html','web','mesh','env','solve','post','angle','alt']:
  for p in D('.').glob(pattern):z.write(p)
 z.write('../A04/THREE-LICENSE.txt','THREE-LICENSE.txt')
 z.write('../A04/three.js','three.js')
 for name in ['AV24','AH24','BH24','BV24','resume','NH24','NV24','BV16','BV20','high','eight','FV24','fEight']:
  for pattern in ['*.log','0/*','system/*','constant/*Properties','postProcessing/loads/*/*.dat','VTK/*/boundary/body.vtp']:
   for p in D(name).glob(pattern):
    if p.is_file():z.write(p,'evidence/'+str(p))
with ZipFile('/workspace/Osprey-CFD.zip') as z:assert z.testzip()==None
