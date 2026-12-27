from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
import csv
p=Path.cwd()
files=set()
for pat in 'RUN.md REVIEW.md *.csv *.png Osprey.html *.py web three.js THREE-LICENSE.txt env mesh solve post job second section xfoil ieee.c polar*.dat xf*.log W.stl Base.stl Round.stl Root.stl Tip.stl ../A04/mass.py ../A04/config.py ../A04/Belly/mesh.json'.split():
 files.update(p.glob(pat))
for x in csv.DictReader(open('results.csv')):
 d=p/x['case']
 assert list(d.glob('VTK/*/boundary/body.vtp'))
 for pat in ['*.log','system/*','constant/*Properties','0/*','postProcessing/loads/*/*.dat','VTK/*/boundary/body.vtp']:
  files.update(d.glob(pat))
out=p.parents[1]/'Osprey-M42.zip'
with ZipFile(out,'w',ZIP_DEFLATED,compresslevel=3) as z:
 for f in sorted(files):
  if f.is_file() and f.name not in ['view.py','editweb.py']:z.write(f,f.resolve().relative_to(p.parent))
with ZipFile(out) as z:
 assert z.testzip() is None
 print(len(z.namelist()),out.stat().st_size)
