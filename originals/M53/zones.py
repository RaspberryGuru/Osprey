"""A07 preliminary sizing field on the stored half-airframe. For inspection only."""
from cuts import *
from scipy.spatial import cKDTree
import csv
tri=T.copy();x,y,z=tri.mean(axis=1).T
E=np.roll(tri,-1,axis=1)-tri
d=np.linalg.norm(E,axis=2)
N=np.cross(E[:,0],-E[:,2]);a=np.linalg.norm(N,axis=1);N/=a[:,None]
# Include neighbouring facets in the curvature screen.
with np.load('surface.npz') as f:
    v=f['xyz']*1000;faces=f['faces']
ev=np.stack([faces,np.roll(faces,-1,axis=1)],axis=2).reshape(-1,2)
ev.sort(axis=1);order=np.lexsort((ev[:,0],ev[:,1]));pairs=order.reshape(-1,2)
assert (ev[pairs[:,0]]==ev[pairs[:,1]]).all()
i,j=(pairs//3).T
theta=np.arccos(np.clip((N[i]*N[j]).sum(axis=1),-1.,1.))
dual=np.linalg.norm(tri.mean(1)[i]-tri.mean(1)[j],axis=1)
curv=np.zeros(len(T))
for f in (i,j):np.maximum.at(curv,f,theta/np.maximum(.01,dual))
# approximate planform, overlaid with masks where parts intersect
u=np.minimum(y/290,1.);k=(1-u*u)**4
l=np.maximum(0,(y-774)/126)
c=260-70*y/900
le=65-c*.25-320*k+118*l**3;te=65+c*.75+135*k-28*l**4
wing=(y>95)&(x>le-4)&(x<te+4)&(z>-38)&(z<65)
front=wing&(x<le+5);rear=wing&(x>te-5)
tip=wing&(y>=774)
shoulder=(y<295)&(y>=45)&(x>-245)&(x<375)&(z>-75)
tail=(x>650)&(z>-80)
junction=(y>320)&(y<480)&(x>-240)&(x<500)
# Proposed chordwise resolution targets in mm, growth limited by distance to source
# bands. These are proposed input controls for a new watertight surface.
h=np.where(wing,2.5,3.)
h=np.where(shoulder|junction|tail,np.minimum(h,.75),h)
h=np.where(tip,np.minimum(h,.5),h)
h=np.where(front|rear|((curv>.24)&(tail|shoulder|junction|tip)),.1,h)
h=np.minimum(h,.1+.12*cKDTree(tri.mean(1)[h==.1]).query(tri.mean(1))[0])
h=np.minimum(h,.75+.12*cKDTree(tri.mean(1)[h<=.75]).query(tri.mean(1))[0])
with open('zones.vtk','w') as f:
 f.write('# vtk DataFile Version 3.0\nA07 proposed local target lengths - mm - no remeshing\nASCII\nDATASET POLYDATA\nPOINTS %d float\n'%len(v))
 np.savetxt(f,v,fmt='%.7f');f.write('POLYGONS %d %d\n'%(len(T),len(T)*4))
 np.savetxt(f,np.column_stack([np.full(len(faces),3),faces]),fmt='%d')
 f.write('CELL_DATA %d\n'%len(T))
 for name,p in [('target_tangent_mm',h),('existing_longest_edge_mm',d.max(1))]:
    f.write('SCALARS '+name+' float 1\nLOOKUP_TABLE default\n')
    np.savetxt(f,p,fmt='%.5f')
print('median, 95th percentile of existing longest edges in mm')
for name,region in [('wing',wing),('nose',front),('trailing',rear),('shoulder',shoulder),('tip',tip),('tail',tail)]:
 print(name,region.sum(),np.percentile(d[region].max(1),[50,95]))
from matplotlib.collections import PolyCollection
from matplotlib.colors import LinearSegmentedColormap,LogNorm
import matplotlib.pyplot as plt
from matplotlib.cm import ScalarMappable
colors=LinearSegmentedColormap.from_list('grid',['#b2401f','#ef9955','#f7e7bd','#48a99d','#28576d'])
fig=plt.figure(figsize=(13,6));fig.patch.set_facecolor('white')
fig.text(.055,.91,'OSPREY   /   A07                                      HALF-AIRFRAME     •     PROPOSED SURFACE SIZING',c='#007c73',fontsize=10,weight='bold')
fig.text(.055,.82,'Concentrate resolution at edges and junctions',color='#132d45',fontsize=21,weight='bold')
ax=fig.add_axes([.04,.115,.70,.63])
# flow left to right, span compressed only by preserving physical aspect, show entire plan
ix=np.argsort(z);ix=ix[y[ix]>=0]
norm=LogNorm(.1,3)
ax.add_collection(PolyCollection(tri[ix,:,:2],facecolors=colors(norm(h[ix])),edgecolor='face',lw=.12))
ax.set_aspect('equal');ax.set_xlim(-540,920);ax.set_ylim(-15,920);ax.axis('off')
for yy in (0,600,900):
 ax.axhline(yy,color='#8896a2',lw=.6,zorder=0,ls='--')
 ax.text(-550,yy,str(yy),ha='right',va='center',fontsize=9,c='#40546a')
ax.text(-490,660,'Span station (mm)',fontsize=9,c='#40546a')
b=fig.add_axes([.718,.61,.23,.026])
cb=fig.colorbar(ScalarMappable(norm=norm,cmap=colors),cax=b,orientation='horizontal',ticks=[.1,.25,.5,1,2,3]);cb.minorticks_off()
cb.set_ticklabels(['0.1','0.25','0.5','1','2','3']);b.set_title('Target surface spacing (mm)',fontsize=11,loc='left',weight='bold',pad=12,color='#152f47')
fig.text(.718,.435,'Use finer spacing where curvature\nor a narrow gap demands it.',fontsize=11,color='#142d43',linespacing=1.5)
fig.text(.718,.248,'Size the first layer separately.\nCheck wall distance, wake resolution\nand convergence on each grid.',fontsize=10,color='#40546a',linespacing=1.55)
fig.text(.055,.04,'Planning overlay on the existing triangles. Regenerate the smooth surface and review the masks before meshing.',fontsize=10,color='#465d70')
fig.savefig('zones.png',dpi=160);fig.savefig('/tmp/zones.png',dpi=85)
