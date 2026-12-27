import vtk as v
from vtk.util.numpy_support import vtk_to_numpy as arr
import numpy as np
from matplotlib.collections import LineCollection
import matplotlib.pyplot as plt
names=['A05','H60','A06']
fig,axes=plt.subplots(3,2,figsize=(10,6),layout='constrained')
for i,name in enumerate(names):
 a=v.vtkSTLReader();a.SetFileName(name+'.stl');a.Update()
 for j,(origin,normal,idx) in enumerate([((0,.004,0),(0,1,0),0),((.074,0,0),(1,0,0),1)]):
  plane=v.vtkPlane();plane.SetNormal(normal);plane.SetOrigin(origin)
  cut=v.vtkCutter();cut.SetCutFunction(plane);cut.SetInputConnection(a.GetOutputPort());cut.Update();c=cut.GetOutput()
  pts=arr(c.GetPoints().GetData())[:,[idx,2]]*1000
  lines=arr(c.GetLines().GetConnectivityArray()).reshape(-1,2)
  ax=axes[i,j];ax.add_collection(LineCollection(pts[lines],linewidth=1.1,color=['#13647a','#c56421','#243b5f'][i]))
  ax.autoscale();ax.set_aspect('equal');ax.set_ylim(-310,120)
  if j:ax.set_xlim(-30,445)
  else:ax.set_xlim(-535,900);ax.set_ylabel(name)
  ax.tick_params(labelsize=7)
axes[0,0].set_title('4 mm off centre • mm')
axes[0,1].set_title('Main spar station • mm')
fig.savefig('sections.png',dpi=145)
