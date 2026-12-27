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
shapes={n:stl(n) for n in ('A07','R50','A06','H60')}
import csv
rows={r['case']:r for f in ['forces.csv','local.csv'] if P(f).exists() for r in csv.DictReader(open(f))}
def numbers(d):
 r=rows[d]
 return f"Lift {float(r['lift']):.2f} N   ·   Drag {float(r['drag']):.3f} N   ·   Pitch Cm {float(r['Cm']):+.4f}"
data={}
for tag,grid,label in [('L',8,'8° local'),('M',10,'9° refined'),('',10,'6° refined'),('M',8,'9° coarse'),('',8,'6° coarse')]:
 for name in ['A07','R50','A06','H60']:
  folder=name+tag+str(grid)
  if list(P(folder).glob('VTK/*/boundary/body.vtp')):
   data[name+'  ·  '+label]=[name,pressure(folder),numbers(folder)]
def encode(x):return json.dumps(x,separators=(',',':'))
print(len(data))
P('CFD.html').write_text(P('web').read_text().replace('LIBRARY',P('three.js').read_text()).replace('SHAPES',encode(shapes)).replace('DATAHERE',encode(data)))
