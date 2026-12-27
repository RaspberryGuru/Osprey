import vtk as v,json,numpy as np,sys
from vtk.util.numpy_support import numpy_to_vtk,numpy_to_vtkIdTypeArray,vtk_to_numpy
from scipy.ndimage import binary_fill_holes
case=sys.argv[1]; tail=case[-1]; path={'A':'A03','B':'A04/Belly','N':'A04/Nose'}[case[0]]
step=1.6
O=np.array([-550.31,-40.13,-295.17])
vol=np.zeros((365,615,935),np.uint8)
for n,c,g,V,F in json.load(open('../'+path+'/mesh.json')):
 if g in ['upper','spar','pin','V' if tail=='H' else 'H'] or 'Cruise_Propeller' in n or 'Pitot' in n or 'Hinge' in n or 'GNSS' in n:continue
 if g=='bay' and n not in ['Camera_Base','Camera_Lens','Starboard_Yoke','Port_Yoke','Starboard_Bearing','Port_Bearing']:continue
 p=np.array(V,dtype=float)
 if g=='moving':
  origin=np.array([74,0,-223] if case[0]=='B' else [-436,0,-158]); a=np.deg2rad(float(sys.argv[2]) if len(sys.argv)>2 else 45)
  p=(p-origin)@np.array([[np.cos(a),0,np.sin(a)],[0,1,0],[-np.sin(a),0,np.cos(a)]])+origin
 if p[:,1].max()<-38:continue
 pts=v.vtkPoints();pts.SetData(numpy_to_vtk(p,deep=True));cells=v.vtkCellArray();cells.SetCells(len(F),numpy_to_vtkIdTypeArray(np.c_[np.full(len(F),3),F].astype('int64').ravel(),deep=True))
 m=v.vtkPolyData();m.SetPoints(pts);m.SetPolys(cells)
 l=np.maximum(1,np.floor((p.min(0)-O)/step).astype(int)-1);h=np.minimum(np.array(vol.shape[::-1])-1,np.ceil((p.max(0)-O)/step).astype(int)+2)
 if any(l>=h):continue
 s=v.vtkPolyDataToImageStencil();s.SetInputData(m);s.SetOutputOrigin(*O);s.SetOutputSpacing(*([step]*3));s.SetOutputWholeExtent(*np.column_stack((l,h-1)).ravel())
 t=v.vtkImageStencilToImage();t.SetInputConnection(s.GetOutputPort());t.SetInsideValue(1);t.SetOutsideValue(0);t.Update()
 vol[tuple(slice(x,y) for x,y in zip(l[::-1],h[::-1]))]|=vtk_to_numpy(t.GetOutput().GetPointData().GetScalars()).reshape(tuple((h-l)[::-1]))
# seal hollow equipment compartment and small joint gaps
x,y,z=[np.arange(k)*step+o for k,o in zip(vol.shape[::-1],O)]
vol[np.ix_((z>-180)&(z<-36),(y>-35)&(y<90),(x>-364)&(x<308))]=1
img=v.vtkImageData();img.SetDimensions(*vol.shape[::-1]);img.SetSpacing(*([step/1000]*3));img.SetOrigin(*(O/1000));img.GetPointData().SetScalars(numpy_to_vtk(vol.ravel()))
mc=v.vtkFlyingEdges3D();mc.SetInputData(img);mc.SetValue(0,.5)
sm=v.vtkWindowedSincPolyDataFilter();sm.SetInputConnection(mc.GetOutputPort());sm.SetNumberOfIterations(24);sm.SetPassBand(.045);sm.NormalizeCoordinatesOn()
dec=v.vtkQuadricDecimation();dec.SetInputConnection(sm.GetOutputPort());dec.SetTargetReduction(.92)
w=v.vtkSTLWriter();w.SetInputConnection(dec.GetOutputPort());w.SetFileTypeToBinary();w.SetFileName(case+'.stl');w.Write()
