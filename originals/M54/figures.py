import numpy as np,csv,sys
from pathlib import Path
import matplotlib as mpl
mpl.use('Agg')
from matplotlib import pyplot as plt
from matplotlib.collections import PolyCollection,LineCollection
from matplotlib.colors import LogNorm,Normalize
from sections import compare
from evaluate import loads
navy='#152d42'; teal='#007c7d';amber='#ce5e27';steel='#73889c';blue='#2759b7'
mpl.rcParams.update({'font.size':10,'axes.spines.right':False,'axes.spines.top':False,'text.color':navy,'axes.labelcolor':navy,'axes.edgecolor':'#bbcbcf','xtick.color':navy,'ytick.color':navy,'axes.titleweight':'bold','axes.titlelocation':'left','grid.color':'#dae4ea','grid.linewidth':.6,'axes.axisbelow':True})
colors={'native6':steel,'native8':teal,'native10':navy,'adapt6':amber,'prior':'#ad7462','CAD':teal,'order6':blue,'order8':'#b93468','wide6':'#898038','far6':'#a1374b','voxel6':'#9d77ac'}
def label(k):return {'CAD':'CAD surface','prior':'M4.8 wall','native6':'N6','native8':'N8','native10':'N10','adapt6':'Local pass','order6':'N6 linear upwind','order8':'N8 linear upwind','wide6':'Wide remesh','far6':'Far field','voxel6':'Raster'}.get(k,k)
def save(fig,name):
 fig.savefig(name+'.png',dpi=170,bbox_inches='tight',pad_inches=.1)
 plt.close(fig)
def plan(case,hot=False):
 w=np.load(case+'/wall.npz')
 centres=w['centre'];start=w['first'];area=w['area'];p=w['p']/98
 a=w['a']
 order=np.argsort(centres[:,2]);order=order[area[order,2]<0]
 verts=np.split(a[:,[1,0]]*1000,start[1:])
 fig,axes=plt.subplots(1,2,figsize=(12,5.8),layout='constrained')
 for ax,data,cmap,norm,ttl,unit in zip(axes,[np.linalg.norm(area,axis=1)**.5*1e3,p],['viridis','RdBu_r'],[LogNorm(.1,16),Normalize(-1.5,.7)],['Wall face size','Upper surface pressure'],['√area (mm)','Pressure coefficient']):
    for sign in [-1,1]:
        ax.add_collection(PolyCollection([verts[j]*[sign,1] for j in order],array=data[order],cmap=cmap,norm=norm,linewidths=0,antialiased=False))
    ax.set_aspect('equal');ax.set_xlim(-935,935);ax.set_ylim(920,-550)
    ax.set_title(ttl);ax.set_xlabel('Span station (mm)');ax.set_ylabel('Longitudinal position (mm)')
    ax.set_facecolor('#f6f8fa')
    c=fig.colorbar(mpl.cm.ScalarMappable(norm=norm,cmap=cmap),ax=ax,orientation='horizontal',pad=.12,aspect=33,shrink=.9)
    c.set_label(unit)
    if ttl.startswith('Wall'):
        c.set_ticks([.1,.25,.5,1,2,4,8,16],labels=['0.1','0.25','0.5','1','2','4','8','16'])
        if hot:
            q=np.loadtxt('marks.csv',delimiter=',',skiprows=1,usecols=(1,2))
            ax.scatter(q[:,1]*1000,q[:,0]*1000,facecolors='none',edgecolors='#ff5218',s=17,lw=1)
 save(fig,'map_'+case)
def outlines(names):
 t=compare(['prior']+names)
 fig,axs=plt.subplots(2,2,figsize=(12,6.5),layout='constrained')
 for ax,y,box,ttl in zip(axs.flat,[600.1,865.1,600.1,600.1],[(5,232,-14,22),(54,220,4,37),(9,24,-7,7),(211,227,-.5,8)],['Outer wing  ·  600.1 mm','Curved tip  ·  865.1 mm','Leading edge  ·  600.1 mm','Trailing edge  ·  600.1 mm']):
    for i,k in enumerate(['prior','native10','adapt6','CAD']):
        if k not in t:continue
        seg=t[k][y]
        ax.add_collection(LineCollection(seg,colors=colors[k],linewidths=[1.4,1.8,1.6,1.3][i],label=label(k),linestyles='--' if k=='CAD' else '-'))
        if i!=3 and box[1]-box[0]<25:ax.scatter(*seg.reshape(-1,2).T,s=5,c=colors[k])
    ax.set(xlim=box[:2],ylim=box[2:],xlabel='x (mm)',ylabel='z (mm)')
    ax.set_title(ttl);ax.grid()
 axs[0,0].legend(frameon=True,ncol=2,loc='lower right',fontsize=8)
 save(fig,'profiles')
def results(names):
 fig,axes=plt.subplots(1,3,figsize=(12,3.75),layout='constrained')
 for ax,i,ttl in zip(axes,[2,1,3],['Lift (N)','Drag (N)','Pitch coefficient']):
    for name in names:
        a=loads(name)
        ax.plot(a[39:,0],a[39:,i],label=label(name),lw=1.6,color=colors[name])
    ax.set_title(ttl);ax.grid();ax.set_xlabel('SIMPLE iteration')
    if i==2:ax.axhline(37.33,color='#ad7462',ls=':',lw=1.3,label='37.33 N')
 handles,labels=axes[0].get_legend_handles_labels()
 fig.legend(handles,labels,loc='outside lower center',ncol=5,frameon=False)
 save(fig,'loads')
if __name__=='__main__':
 names=sys.argv[1:]
 outlines(names)
 results(names)
 for k in ('native10','adapt6'):
    if k in names:plan(k,k=='adapt6')
