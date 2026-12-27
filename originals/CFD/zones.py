from pathlib import Path
import numpy as np,sys
from vtkmodules.vtkIOXML import vtkXMLPolyDataReader
from vtkmodules.vtkFiltersCore import vtkTriangleFilter
from vtkmodules.util.numpy_support import vtk_to_numpy
def integrate(d,alpha):
 f=sorted(Path(d).glob('VTK/*/boundary/body.vtp'))[-1]
 r=vtkXMLPolyDataReader();r.SetFileName(str(f));r.Update()
 t=vtkTriangleFilter();t.SetInputConnection(r.GetOutputPort());t.Update();s=t.GetOutput()
 p=vtk_to_numpy(s.GetCellData().GetArray('p'))
 a,b,c=vtk_to_numpy(s.GetPoints().GetData())[vtk_to_numpy(s.GetPolys().GetConnectivityArray()).reshape(-1,3)].transpose(1,0,2)
 F=1.204*np.cross(b-a,c-a)*p[:,None]
 x,y,z=((a+b+c)/3).T
 mask=(y<.11)&(z<-.03)
 ax=np.deg2rad(alpha)
 D=F@np.array([np.cos(ax),0,np.sin(ax)])
 return {k:float(D[v].sum()) for k,v in dict(total=x<10,fore=mask&(x<-.31),aft=mask&(x>.313)&(x<.515),under=(z<-.193)&(x>-.31),outer_wing=(y>.55)&(x<.30),tail=x>.7).items()}
if __name__=='__main__':print(integrate(sys.argv[1],6))
