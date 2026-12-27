import sys
from pathlib import Path
import numpy as np,json
import vtk as v
from vtk.util.numpy_support import numpy_to_vtk,numpy_to_vtkIdTypeArray,vtk_to_numpy
from wing import export
step=1.6
O=np.array([-550.31,-40.13,-295.17])
vol=np.zeros((365,615,935),np.uint8)
for n,c,g,V,F in json.load(open('../A04/Belly/mesh.json')):
 if n=='Detachable_Pod' or g in ['upper','spar','pin','V'] or 'Cruise_Propeller' in n or 'Pitot' in n or 'Hinge' in n or 'GNSS' in n:continue
 if g=='bay' and n not in ['Camera_Base','Camera_Lens','Starboard_Yoke','Port_Yoke','Starboard_Bearing','Port_Bearing']:continue
 p=np.array(V,dtype=float)
 if sys.argv[1] in ("Wing","Both","Mid") and n.split("_",1)[-1] in ("Wing","Wing_Accent","Wingtip"):
  a=np.radians((1 if sys.argv[1]=="Mid" else 2)*abs(p[:,1])/900); dx=p[:,0]-65;z=p[:,2].copy()
  p[:,0]=65+dx*np.cos(a)-z*np.sin(a);p[:,2]=dx*np.sin(a)+z*np.cos(a)
 if g=='moving':
  origin=np.array([74,0,-223]);a=np.pi/4
  p=(p-origin)@np.array([[np.cos(a),0,np.sin(a)],[0,1,0],[-np.sin(a),0,np.cos(a)]])+origin
 if p[:,1].max()<-38:continue
 pts=v.vtkPoints();pts.SetData(numpy_to_vtk(p,deep=True));cells=v.vtkCellArray();cells.SetCells(len(F),numpy_to_vtkIdTypeArray(np.c_[np.full(len(F),3),F].astype('int64').ravel(),deep=True))
 m=v.vtkPolyData();m.SetPoints(pts);m.SetPolys(cells)
 l=np.maximum(1,np.floor((p.min(0)-O)/step).astype(int)-1);h=np.minimum(np.array(vol.shape[::-1])-1,np.ceil((p.max(0)-O)/step).astype(int)+2)
 if any(l>=h):continue
 s=v.vtkPolyDataToImageStencil();s.SetInputData(m);s.SetOutputOrigin(*O);s.SetOutputSpacing(*([step]*3));s.SetOutputWholeExtent(*np.column_stack((l,h-1)).ravel())
 t=v.vtkImageStencilToImage();t.SetInputConnection(s.GetOutputPort());t.SetInsideValue(1);t.SetOutsideValue(0);t.Update()
 vol[tuple(slice(x,y) for x,y in zip(l[::-1],h[::-1]))]|=vtk_to_numpy(t.GetOutput().GetPointData().GetScalars()).reshape(tuple((h-l)[::-1]))
x,y,z=[np.arange(k)*step+o for k,o in zip(vol.shape[::-1],O)]
X,Y,Z=np.meshgrid(x,y[:150],z[50:220],indexing='ij',sparse=True)
# Continuous loft, full equipment envelope retained in central section
def generate(name,n,blend=False):
 a=vol.copy()
 w,nose,aft=(92,220,250) if name in ("Pod","Both") else (103,137,167)
 if name=="Mid":w,nose,aft,n=97.5,178.5,208.5,3.5
 f=np.sqrt(np.clip(1-(np.maximum(nose-467-X,0)/nose)**2-(np.maximum(X+aft-465,0)/aft)**2,0,1))
 body=(abs(Y/w)**n+abs((Z+110)/81)**n)<f**n
 if blend:
  # underside shoulder retreats smoothly from the wing to the pod side
  r=np.abs(Y)
  envelope=np.clip(1-((X-119)/108)**2,0,1)
  width=95+119*envelope
  zz=np.clip((width-r)/(width-60),0,1)
  thick=140*envelope*zz**2
  body|=(Z<1)&(Z> 1-thick)&(r<width)&(X>11)&(X<227)
 # bridge skids to rounded shell
 body|=(abs(abs(X)-140)<16)&(abs(abs(Y)-84)<9)&(Z<-142)&(Z>-189)
 a[50:220,:150,:]|=body.T
 img=v.vtkImageData();img.SetDimensions(*a.shape[::-1]);img.SetSpacing(*([step/1000]*3));img.SetOrigin(*(O/1000));img.GetPointData().SetScalars(numpy_to_vtk(a.ravel()))
 mc=v.vtkFlyingEdges3D();mc.SetInputData(img);mc.SetValue(0,.5)
 sm=v.vtkWindowedSincPolyDataFilter();sm.SetInputConnection(mc.GetOutputPort());sm.SetNumberOfIterations(24);sm.SetPassBand(.045);sm.NormalizeCoordinatesOn()
 dec=v.vtkQuadricDecimation();dec.SetInputConnection(sm.GetOutputPort());dec.SetTargetReduction(.92)
 w=v.vtkSTLWriter();w.SetInputConnection(dec.GetOutputPort());w.SetFileTypeToBinary();w.SetFileName(name+'.stl');w.Write()
generate(sys.argv[1],3 if sys.argv[1] in ("Pod","Both") else 4)
