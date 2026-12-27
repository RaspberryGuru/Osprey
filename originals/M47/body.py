import sys
from pathlib import Path
import numpy as np,json
import vtk as v
from vtk.util.numpy_support import numpy_to_vtk,numpy_to_vtkIdTypeArray,vtk_to_numpy
from scipy.ndimage import binary_fill_holes
name=sys.argv[1]
step=1.6
O=np.array([-550.31,-40.13,-295.17])
vol=np.zeros((365,615,935),np.uint8)
items=json.load(open('../A07/mesh.json'))
items.append(json.load(open('pod.json')))
root={'envelope','shell','roof'}
items.sort(key=lambda r:r[2] not in root)
pending=name=='R50'
for n,c,g,V,F in items:
 if pending and g not in root:
  from fillet import fillet
  fillet(vol,O,step)
  pending=False
 if g=='lid':continue
 if g in ['upper','pin','V'] or 'Cruise_Propeller' in n or 'Pitot' in n or 'Hinge' in n or 'GNSS' in n:continue
 if g=='bay' and n not in ['Camera_Base','Camera_Lens','Starboard_Yoke','Port_Yoke','Starboard_Bearing','Port_Bearing']:continue
 p=np.array(V,dtype=float)
 if g=='moving':
  origin=np.array([74,0,-223]);a=np.pi/4
  p=(p-origin)@np.array([[np.cos(a),0,np.sin(a)],[0,1,0],[-np.sin(a),0,np.cos(a)]])+origin
 p[:,2]+=60
 if p[:,1].max()<-38:continue
 pts=v.vtkPoints();pts.SetData(numpy_to_vtk(p,deep=True));cells=v.vtkCellArray();cells.SetCells(len(F),numpy_to_vtkIdTypeArray(np.c_[np.full(len(F),3),F].astype('int64').ravel(),deep=True))
 m=v.vtkPolyData();m.SetPoints(pts);m.SetPolys(cells)
 l=np.maximum(1,np.floor((p.min(0)-O)/step).astype(int)-1);h=np.minimum(np.array(vol.shape[::-1])-1,np.ceil((p.max(0)-O)/step).astype(int)+2)
 if any(l>=h):continue
 s=v.vtkPolyDataToImageStencil();s.SetInputData(m);s.SetOutputOrigin(*O);s.SetOutputSpacing(*([step]*3));s.SetOutputWholeExtent(*np.column_stack((l,h-1)).ravel())
 t=v.vtkImageStencilToImage();t.SetInputConnection(s.GetOutputPort());t.SetInsideValue(1);t.SetOutsideValue(0);t.Update()
 vol[tuple(slice(x,y) for x,y in zip(l[::-1],h[::-1]))]|=vtk_to_numpy(t.GetOutput().GetPointData().GetScalars()).reshape(tuple((h-l)[::-1]))
# Close the sacrificial extension beyond the symmetry plane and remove internal cavities
from scipy.ndimage import gaussian_filter
vol[:,:2,:]=0
vol[:,:106,:]=binary_fill_holes(vol[:,:106,:])
a=gaussian_filter(vol.astype('float32'),.61,truncate=3)
print('filled',a.sum(),flush=True)
if True:
 img=v.vtkImageData();img.SetDimensions(*a.shape[::-1]);img.SetSpacing(*([step/1000]*3));img.SetOrigin(*(O/1000));img.GetPointData().SetScalars(numpy_to_vtk(a.ravel()))
 mc=v.vtkFlyingEdges3D();mc.SetInputData(img);mc.SetValue(0,.491)
 sm=v.vtkWindowedSincPolyDataFilter();sm.SetInputConnection(mc.GetOutputPort());sm.SetNumberOfIterations(24);sm.SetPassBand(.045);sm.NormalizeCoordinatesOn()
 dec=v.vtkQuadricDecimation();dec.SetInputConnection(sm.GetOutputPort());dec.SetTargetReduction(.90)
 w=v.vtkSTLWriter();w.SetInputConnection(dec.GetOutputPort());w.SetFileTypeToBinary();w.SetFileName(name+'.stl');w.Write()
