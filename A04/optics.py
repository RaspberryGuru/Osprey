from config import *
import json,csv, numpy as np
from vtkmodules.vtkCommonDataModel import vtkPolyData,vtkCellArray,vtkStaticCellLocator
from vtkmodules.vtkCommonCore import vtkPoints,reference
from vtkmodules.util.numpy_support import numpy_to_vtk,numpy_to_vtkIdTypeArray
verts=[];faces=[];labels=[]
for n,c,g,v,f in json.load(open('mesh.json')):
 if g in ('moving','H'):continue
 faces.extend(np.array(f)+len(verts));verts.extend(v);labels.extend([n]*len(f))
m=vtkPolyData();pts=vtkPoints();pts.SetData(numpy_to_vtk(np.array(verts),deep=True));m.SetPoints(pts)
cells=vtkCellArray();cells.SetCells(len(faces),numpy_to_vtkIdTypeArray(np.c_[np.full(len(faces),3),faces].astype('int64').flatten(),deep=True));m.SetPolys(cells)
tree=vtkStaticCellLocator();tree.SetDataSet(m);tree.BuildLocator()
out=csv.writer(open('sweep.csv','w'));out.writerow(['degrees_down','rays_blocked_of_187','parts','lens_ground_mm'])
for angle in range(91):
 a=np.radians(angle);u=np.array([-np.cos(a),0,-np.sin(a)]);d=np.array([np.sin(a),0,-np.cos(a)])
 eye=np.array([X,0,Z])+31*u
 hits=[]
 for h in np.linspace(-1,1,17):
  for v in np.linspace(-1,1,11):
   end=eye+2200*(u+d*v*np.tan(np.radians(20.5))+np.array([0,h*np.tan(np.radians(33)),0]))
   cid=reference(0)
   if tree.IntersectWithLine(eye,end,.0001,reference(0.),[0.]*3,[0.]*3,reference(0),cid):
    hits.append(labels[int(cid)])
 out.writerow([angle,len(hits),'/'.join(sorted(set(hits))),round(eye[2]-10*np.cos(a)+(268 if belly else 207),2)])
