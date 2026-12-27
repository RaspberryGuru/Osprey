from pathlib import Path
from summarize import cases,data
from shapes import transform
import numpy as np,vtk as v,json
from vtk.util.numpy_support import vtk_to_numpy as arr
def pressure(name):
 d=Path(name+'T')
 f=next(d.glob('VTK/*/boundary/body.vtp'))
 r=v.vtkXMLPolyDataReader();r.SetFileName(str(f));r.Update()
 t=v.vtkTriangleFilter();t.SetInputConnection(r.GetOutputPort());t.Update()
 a=t.GetOutput()
 pts=arr(a.GetPoints().GetData()).astype(float)
 faces=arr(a.GetPolys().GetConnectivityArray()).copy()
 cp=arr(a.GetPointData().GetArray('p')).astype(float)/98
 assert np.isfinite(cp).all()
 return pts,faces,cp
report={}
rows={r['name']:r for r in data('transient.csv')}
for name,c in cases.items():
 coords,indices,cp=pressure(name)
 if name=='B':base=coords;idx=indices
 assert np.max(abs(coords-transform(base,c["p"])))<2e-6
 assert np.abs(coords-base).max()<.04
 r=rows[name]
 label='A07' if name=='B' else name
 report[label]=dict(tri=indices.tolist(),xyz=coords.round(6).ravel().tolist(),cp=cp.round(5).tolist(),p=c['p'],alpha=c['angle'],D=float(r['drag_N']),L=float(r['lift_N']),delta=float(r['delta_adjusted_N']))
Path('Osprey-G1.html').write_text(Path('template.html').read_text().replace('LIBRARY',Path('three.js').read_text()).replace('CASEDATA',json.dumps(report,separators=(',',':'))))
