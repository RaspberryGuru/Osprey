from cadquery import Shape
import numpy as np
h=Shape.importBrep('A07.brep')
assert h.isValid()
h.exportStl('occ-mm.stl',tolerance=.04,angularTolerance=.10,relative=False,parallel=True)
a=np.fromfile('occ-mm.stl',dtype=[('n','<f4',3),('v','<f4',(3,3)),('att','<u2')],offset=84)
a['v']*=.001
v=a['v'].astype(float);n=np.cross(v[:,1]-v[:,0],v[:,2]-v[:,0]);mag=np.linalg.norm(n,axis=1)
print(len(a),mag.sum()/2,(n*v[:,0]).sum()/6,mag.min())
a=a[mag>0]
with open('occ.stl','wb') as f:
 f.write(bytes(80));f.write(np.uint32(len(a)).tobytes());a.tofile(f)
