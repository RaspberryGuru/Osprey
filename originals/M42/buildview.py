from pathlib import Path
import numpy as np,vtk as v,json
from vtk.util.numpy_support import vtk_to_numpy
P=Path
def stl(name):
 r=v.vtkSTLReader();r.SetFileName(name+'.stl');r.Update()
 clip=v.vtkPlane();clip.SetOrigin(0,0,0);clip.SetNormal(0,1,0)
 a=v.vtkClipPolyData();a.SetInputConnection(r.GetOutputPort());a.SetClipFunction(clip)
 b=v.vtkTriangleFilter();b.SetInputConnection(a.GetOutputPort());b.Update()
 s=b.GetOutput()
 return [vtk_to_numpy(s.GetPoints().GetData()).astype(float).round(5).ravel().tolist(),vtk_to_numpy(s.GetPolys().GetConnectivityArray()).tolist()]
def pressure(d):
 f=sorted(P(d).glob('VTK/*/boundary/body.vtp'))[-1]
 r=v.vtkXMLPolyDataReader();r.SetFileName(str(f));r.Update()
 a=v.vtkTriangleFilter();a.SetInputConnection(r.GetOutputPort());a.Update();s=a.GetOutput()
 return [vtk_to_numpy(s.GetPoints().GetData()).astype(float).round(5).ravel().tolist(),vtk_to_numpy(s.GetPolys().GetConnectivityArray()).tolist(),(vtk_to_numpy(s.GetPointData().GetArray('p'))/98).astype(float).round(4).tolist()]
data={}
for name,tag in [('Tip','04  Curved tips'),('Root','03  Blended roots'),('Round','02  Rounded pod'),('Base','01  Original A04'),('W','Wing only')]:
 data[tag]=[stl(name),pressure(name+'12') if list(P(name+'12').glob('VTK/*/boundary/body.vtp')) else None]
for case in ['W16','W20','LW12','LW16','LW20']:
 if list(P(case).glob('VTK/*/boundary/body.vtp')):data['Wing · '+case]=[data['Wing only'][0],pressure(case)]
P('Osprey.html').write_text(P('web').read_text().replace('LIBRARY',P('three.js').read_text()).replace('DATAHERE',json.dumps(data,separators=(',',':'))))
