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
if __name__=='__main__':
 rows=[]
 for label in ['Round','Both']:
  for n in (8,10,12,14,16):
   d=Path(label+'Nine'+str(n))
   if n in (12,16) and (Path('extended')/d/'VTK').exists():d=Path('extended')/d
   files=list(d.rglob('body.vtp'))
   if not files:continue
   p=max(files,key=lambda p:int(p.parents[1].name.split('_')[-1]))
   area,lift=tail(p)
   rows.append(dict(shape=label,grid=n,coverage_pct=area,iteration=p.parents[1].name.split('_')[-1],central_tail_pressure_z_N=lift))
 save('tail',rows)
