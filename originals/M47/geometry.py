import vtk as v,numpy as np
from vtk.util.numpy_support import vtk_to_numpy as arr
from matplotlib.collections import LineCollection
import matplotlib.pyplot as plt
from pathlib import Path
from audit import save
def surface(name):
 if name in ('A06','H60','A07','R50'):
  r=v.vtkSTLReader();r.SetFileName(name+'.stl')
 else:
  r=v.vtkXMLPolyDataReader();r.SetFileName(str(next(Path(name).glob('VTK/*/boundary/body.vtp'))))
 r.Update()
 t=v.vtkTriangleFilter();t.SetInputConnection(r.GetOutputPort());t.Update()
 return t.GetOutput()
def distances(a,b):
 pp=arr(a.GetPoints().GetData());tri=arr(a.GetPolys().GetConnectivityArray()).reshape(-1,3)
 pts=pp[tri].astype(float)*1000
 x,y,z=pts.mean(1).T
 roi=(x>=-235)&(x<=378)&(y>=41)&(y<=139)&(z>=-92)&(z<=33)
 pts=pts[roi]
 areas=np.linalg.norm(np.cross(pts[:,1]-pts[:,0],pts[:,2]-pts[:,0]),axis=1)/2
 samples=pts.mean(1)*.001
 loc=v.vtkStaticCellLocator();loc.SetDataSet(b);loc.BuildLocator()
 q=[0.,0.,0.];i=v.reference(0);s=v.reference(0);dist=v.reference(0.)
 d=[]
 for p in samples:
  loc.FindClosestPoint(p,q,i,s,dist);d.append(float(dist)**.5*1000)
 d=np.array(d);order=np.argsort(d)
 return dict(mean_mm=np.average(d,weights=areas),p95_mm=np.interp(.95,np.cumsum(areas[order])/areas.sum(),d[order]),max_mm=d.max(),area_above_2mm_pct=np.average(d>2,weights=areas)*100)
def section(name,x):
 a=surface(name);plane=v.vtkPlane();plane.SetNormal(1,0,0);plane.SetOrigin(x/1000,0,0)
 cut=v.vtkCutter();cut.SetCutFunction(plane);cut.SetInputData(a);cut.Update();c=cut.GetOutput()
 pts=arr(c.GetPoints().GetData())[:,1:]*1000
 lines=arr(c.GetLines().GetConnectivityArray()).reshape(-1,2)
 return pts[lines]
if __name__=='__main__':
 rows=[]
 for a,b in [('H60','A07'),('A06','A07'),('A07','R50'),('A078','R508'),('A0710','R5010'),('A07L8','R50L8')]:
  if len(a)>3 and not list(Path(b).glob('VTK/*/boundary/body.vtp')):continue
  r=dict(source=a,target=b,**distances(surface(a),surface(b)))
  rows.append(r);print(r,flush=True)
 save('root_geometry',rows)
 names=['A06','H60','A07','R50']
 colors=['#91a1b4','#2275bd','#122f4b','#e06226']
 fig,axs=plt.subplots(1,3,figsize=(13,4.9))
 fig.subplots_adjust(top=.75,bottom=.19,left=.065,right=.99,wspace=.21)
 for i,(ax,x) in enumerate(zip(axs,[-60,74,218])):
  for n,c in zip(names,colors):
   ax.add_collection(LineCollection(section(n,x),color=c,linewidth=2 if n!='H60' else 4.8,label=n))
  ax.set_aspect('equal');ax.set_xlim(36,178);ax.set_ylim(-91,33)
  ax.set_title(f'X = {x} mm',fontsize=11,loc='left',color='#122f4b',weight='bold')
  ax.spines[['top','right']].set_visible(False)
  ax.set_xlabel('Distance from centreline (mm)');ax.grid(alpha=.13);ax.set_axisbelow(True)
  ax.tick_params(labelsize=8)
 axs[0].set_ylabel('Height in flow model (mm)')
 fig.legend(*axs[0].get_legend_handles_labels(),ncol=4,frameon=False,loc='upper right',bbox_to_anchor=(.99,.97))
 fig.text(.052,.91,'Osprey    /    Wing–pod intersection',weight='bold',size=17,color='#122f4b')
 fig.text(.052,.84,'Sections of the sealed CFD inputs   •   Starboard side   •   R50 uses a 50 mm rolling sphere',size=10,color='#48627a')
 fig.text(.052,.044,'H60 and A07 nearly coincide. The orange curve shows where the blend fills the lower corner.',size=10,color='#48627a')
 fig.savefig('Sections.png',dpi=160)
