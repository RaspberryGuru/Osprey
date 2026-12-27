from pathlib import Path
import numpy as np, vtk
from vtk.util.numpy_support import vtk_to_numpy as arr
from audit import save
def read(p):
 r=vtk.vtkXMLPolyDataReader();r.SetFileName(str(p));r.Update()
 t=vtk.vtkTriangleFilter();t.SetInputConnection(r.GetOutputPort());t.Update()
 a=t.GetOutput()
 return arr(a.GetPoints().GetData())[arr(a.GetPolys().GetConnectivityArray()).reshape(-1,3)],arr(a.GetCellData().GetArray("p"))
rows=[]
import csv
for row in list(csv.DictReader(open('forces.csv')))+(list(csv.DictReader(open('local.csv'))) if Path('local.csv').exists() else []):
 d=Path(row['case'])
 points,pres=read(next(d.glob('VTK/*/boundary/body.vtp')))
 x,y,z=points.mean(1).T
 normal=np.cross(points[:,1]-points[:,0],points[:,2]-points[:,0])/2
 a=np.radians(float(row['alpha']))
 r=dict(case=d.name)
 center=(x<=.73)&(y<=.29)
 root=center&(x>=-.235)&(x<=.378)&(y>=.041)&(y<=.139)&(z>=-.092)&(z<=.033)
 masks={'root':root,'aft':x>.73,'outer':(x<=.73)&(y>.29),'inner_other':center&~root}
 for key,mask in masks.items():
  area=normal[mask].astype(float)
  fx,fy,fz=(area*pres[mask,None]).sum(0)*2*1.204
  r[key+'_pressure_drag']=fx*np.cos(a)+fz*np.sin(a)
  r[key+'_pressure_lift']=fz*np.cos(a)-fx*np.sin(a)
 r['remaining_drag']=float(row['drag'])-sum(r[k+'_pressure_drag'] for k in masks)
 rows.append(r)
save('pressure_regions',rows)
