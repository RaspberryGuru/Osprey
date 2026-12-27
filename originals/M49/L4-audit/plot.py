from pathlib import Path
import numpy as np,os,sys
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.patches import Rectangle
import csv
from unittest.mock import patch
base=Path(__file__).resolve().parent
os.chdir(base.parent)
sys.path.insert(0,str(base.parent))
from wing import transform
import mesh
from matplotlib.ticker import MultipleLocator
ink='#103249';teal='#057f79';slate='#4e6778';red='#b23f24';amber='#bb6614'
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'axes.spines.top':False,'axes.spines.right':False,'axes.spines.left':False,'axes.spines.bottom':False,'axes.labelcolor':slate,'xtick.color':slate,'ytick.color':slate,'text.color':ink,'xtick.major.size':0,'ytick.major.size':0})
fig=plt.figure(figsize=(13,13),facecolor='white')
def text(x,y,s,sz=11,color=ink,weight='normal',**kw):
 fig.text(x,y,s,fontsize=sz,color=color,fontweight=weight,**kw)
text(.055,.964,'OSPREY     /     L4 CALIBRATION                                          14 m/s     •     8 mm grid     •     1 second per case',11,teal,'bold')
text(.055,.925,'Lift stayed well below the OpenFOAM reference',23,ink,'bold')
text(.055,.894,'Shading marks the two 0.2 s windows. Drift limits are 5% of the mean for forces and 0.02 for pitch.',12,slate)
data=np.loadtxt(base/'force-history.csv',delimiter=',',skiprows=1)
t=data[:,0];rows=list(csv.DictReader((base/'drift.csv').open()))
for i,k in enumerate(['A07','C2']):
 for j,lab in enumerate(['Lift (N)','Drag (N)','Pitch coefficient']):
  x=.075+.471*i;y=.709-.191*j
  ax=fig.add_axes([x,y,.387,.124])
  col=[teal,amber,"#755898"][j]
  idx=i*3+[1,0,2][j]
  r=rows[idx];delta=float(r['drift']);ref=float(r['reference']); flag='PASS' if r['drift_pass']=='True' else 'FAIL'; dd=f'{100*delta/float(r["mean"]):.2f}%' if j!=2 else f'{delta:.4f}'
  text(x,y+.136,f'{k}   /   {lab}',13,ink,'bold')
  text(x+.387,y+.136,f"{dd} drift    {flag}",11,teal if flag=="PASS" else red,'bold',ha='right')
  ax.axvspan(.6,.8,color='#eaf2f7');ax.axvspan(.8,1,color='#dce8ee')
  ax.set_xlim(0,1);ax.set_ylim([(0,43),(0,30),(-.9,.9)][j]);ax.yaxis.set_major_locator(MultipleLocator([10,10,.4][j]))
  ax.grid(axis='y',color=slate,alpha=.13);ax.tick_params(pad=6,labelsize=10)
  ax.plot(t[t>=.05],data[t>=.05,i*4+[2,1,3][j]],color=col,lw=1.25)
  ax.axhline(ref,color=ink,ls=(0,(4,3)),lw=1.3)
  for n,q in enumerate(['mean_0.6_0.8','mean_0.8_1']):
   ax.hlines(float(r[q]),.6+n*.2,.8+n*.2,colors=ink,lw=2.5)
  if j==2:ax.set_xlabel('Simulated time (s)',fontsize=10)
  else:ax.set_xticklabels([])
  if j!=2:ax.text(.02,ref+(1.4 if j==0 else -3.6),f'OpenFOAM {ref:.2f} N',fontsize=9,backgroundcolor='white')
text(.055,.242,'How grid alignment changes the same A07 wing',17,ink,'bold')
text(.055,.217,'Section at 668 mm from centre. The outline is fixed. Blue squares show the solid cells the flow solver sees.',11,slate)
with np.load('surface.npz') as z:
 tri=z['xyz'][z['faces']].astype(float)*1000
seg=[]
for v in tri[(tri[:,:,1].min(1)<668)&(tri[:,:,1].max(1)>668)]:
 points=[]
 for a,b in zip(v,np.roll(v,-1,axis=0)):
  if (a[1]<668)!=(b[1]<668):
   p=a+(668-a[1])/(b[1]-a[1])*(b-a);points.append([p[0],p[2]])
 if len(points)==2:seg.append(points)
for i,shift in enumerate([0,4]):
 x=.075+.471*i
 with patch.object(mesh,'transform',lambda xyz,p:transform(xyz,p)+[0,0,.001*shift]):
  m,x0,z0=mesh.raster([0]*4,.008)
 mask=m[:,83,:]
 ax=fig.add_axes([x,.086,.387,.089])
 ax.set(xlim=(0,236),ylim=(-21,35),aspect='equal')
 for z,u in zip(*np.where(mask)):
  ax.add_patch(Rectangle((x0*1000+8*u,z0*1000+8*z-shift),8,8,fc='#9ecde4',ec='#fff',lw=.6))
 ax.add_collection(LineCollection(seg,color=ink,lw=1.6))
 ax.set_axis_off()
 text(x,.181,['Original grid','Grid shifted by half a cell'][i],12,ink,'bold')
 text(x,.084,f'{np.count_nonzero(mask.any(0))*8} mm of chord represented at this section',10,slate)
text(.055,.046,'Raw samples from 0.05 s onward. Solid dark bars show window means. Dashed lines show OpenFOAM means. Pitch uses the corrected reference.',9.6,slate)
text(.055,.027,'The grid comparison tests geometry only. It cannot establish the source of the force errors or the aircraft’s flight stability.',9.6,slate)
fig.savefig(base/'Osprey-L4.png',dpi=175)

