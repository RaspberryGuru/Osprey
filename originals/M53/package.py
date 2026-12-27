from pathlib import Path
import zipfile, hashlib
root=Path('.')
names=['C0','Wall0','Wall1','Wall2','Wall3','Order']
files={}
for pattern in ['*.csv','*.png','*.html','*.vtk','*.npy','*.npz','*.cu','*.py','README.md','template/**/*','raw/*','reference.log','audit.log','control.log','profiles.log','zones.log','rest.log','smooth.log','verification.txt','*.sh']:
 for p in root.glob(pattern):
    if p.is_file() and p.name not in ['solve.sh','quality.py','run.py','original.npy','package.py','viewercheck.py']:files[str(p)]=p
for n in names:
 for pat in ['check','grid.npy','surface.csv','600/p','600/yPlus','yplus','solve','system/*','postProcessing/*/*/*.dat']:
    for p in Path(n).glob(pat):files[str(p)]=p
 files[n+'.mesh.log']=Path(n+'.mesh.log')
for pattern in ['constant/polyMesh/points','constant/polyMesh/faces','constant/polyMesh/owner','constant/polyMesh/boundary','constant/triSurface/body.stl','1/p','system/controlDict','postProcessing/loads/0/coefficient.dat','postProcessing/yPlus/1/yPlus.dat']:
 files['BT/'+pattern]=Path('../M48/BT')/pattern
for p in ['air.cu','flow.py','grid.py','surface.npz','air2_start.csv']:
 assert Path(p).read_bytes()==(Path('../M52')/p).read_bytes()
with zipfile.ZipFile('Osprey-M53-audit.zip','w',compression=zipfile.ZIP_DEFLATED,compresslevel=4) as z:
 manifest=''
 for name,p in sorted(files.items()):
    z.write(p,name);manifest+=hashlib.sha256(p.read_bytes()).hexdigest()+'  '+name+'\n'
 z.writestr('SHA256SUMS',manifest)
with zipfile.ZipFile('Osprey-M53-audit.zip') as z:assert z.testzip() is None
print(len(files),'files',Path('Osprey-M53-audit.zip').stat().st_size)
