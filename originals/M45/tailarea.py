from pathlib import Path
import numpy as np, vtk
from vtk.util.numpy_support import vtk_to_numpy as arr
from assess import save
def read(p):
 r=vtk.vtkXMLPolyDataReader();r.SetFileName(str(p));r.Update()
 t=vtk.vtkTriangleFilter();t.SetInputConnection(r.GetOutputPort());t.Update()
 a=t.GetOutput()
 return arr(a.GetPoints().GetData())[arr(a.GetPolys().GetConnectivityArray()).reshape(-1,3)],arr(a.GetCellData().GetArray('p'))
def tail(p):
 points,pres=read(p)
 x,y,z=points.mean(1).T
 normal=np.cross(points[:,1]-points[:,0],points[:,2]-points[:,0])/2
 mask=(x>.735)&(x<.865)&(y<.29)&(abs(z+.018)<.022)
 nz=normal[mask,2]
 area=np.abs(nz).sum()/2
 return float(area/.029*100),float((nz*pres[mask]).sum()*2*1.204)
rows=[]
for shape in ['Round','Both']:
 for n in (8,10,12):
  d=Path(shape+str(n))
  if (Path('extra')/d/'VTK').exists():d=Path('extra')/d
  files=list(d.rglob('body.vtp'))
  if not files:continue
  p=files[-1]
  area,lift=tail(p)
  rows.append(dict(shape=shape,grid=n,spacing_mm=3000/n/128,area_pct=area,vertical_pressure_N=lift))
save('tail',rows)
