"""Double all six outer dimensions of the mirrored box, retaining the inner 3m cube verbatim."""
import numpy as np,shutil
from wall import arr,Path
root=Path('far6')
root.mkdir()
for name in ('system','0','constant'):shutil.copytree('native6/'+name,root/name)
shutil.copy('native6/mesh.log',root/'mesh.log')
p=root/'constant/polyMesh/points'
raw=p.read_bytes()
values,end=arr(raw,'<f8',3)
orig=values.reshape(-1,3)
xyz=orig.copy()
for i in range(3):
 for sign in [-1,1]:
    coord=orig[:,i]*sign
    far=coord.max()
    if far<1.5:continue
    mask=coord>1.5
    xyz[mask,i]+=sign*far*((coord[mask]-1.5)/(far-1.5))**1.4
assert (xyz[np.max(abs(orig),axis=1)<=1.5]==orig[np.max(abs(orig),axis=1)<=1.5]).all()
print('points moved',np.any(xyz!=orig,axis=1).sum(),xyz.min(0),xyz.max(0))
p.write_bytes(raw[:end-values.nbytes]+xyz.tobytes()+raw[end:])
