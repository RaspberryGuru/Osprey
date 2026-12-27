from pathlib import Path
import json,numpy as np
import vtk as v
from vtk.util.numpy_support import vtk_to_numpy
names=['AH24','AV24','BH24','resume','NH24','NV24','high','eight','FV24','fEight']
def data(d):
 f=sorted(Path(d).glob('VTK/*/boundary/body.vtp'))[-1]
 r=v.vtkXMLPolyDataReader();r.SetFileName(str(f));r.Update()
 t=v.vtkTriangleFilter();t.SetInputConnection(r.GetOutputPort());t.Update();s=t.GetOutput()
 coords=vtk_to_numpy(s.GetPoints().GetData())
 cp=vtk_to_numpy(s.GetPointData().GetArray('p'))/98
 idx=vtk_to_numpy(s.GetPolys().GetConnectivityArray())
 print(d,cp.min(),cp.max(),coords.min(0),coords.max(0))
 return [np.round(coords.astype(float),5).ravel().tolist(),idx.tolist(),cp.round(4).astype(float).round(4).tolist()]
records={dict(resume='BV24',high='BV limited',eight='BV 8°',fEight='FV 8°').get(n,n):data(n) for n in names if list(Path(n).glob('VTK/*/boundary/body.vtp'))}
Path('pressure.html').write_text(Path('web').read_text().replace('LIBRARY',Path('three.js').read_text()).replace('DATAHERE',json.dumps(records,separators=(',',':'))))
