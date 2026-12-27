from profiles import *
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.ticker import PercentFormatter
import matplotlib as mpl
ink='#142D43';slate='#465D70';rust='#B84C23';green='#007C73';light='#DAE3EA';blue='#2857a3'
mpl.rcParams.update({'axes.titlecolor':ink,'text.color':ink,'axes.labelcolor':slate,'xtick.color':slate,'ytick.color':slate,'font.size':10,'font.family':'DejaVu Sans','axes.spines.top':False,'axes.spines.right':False,'axes.edgecolor':light,'axes.axisbelow':True})
def save(fig,name):
    fig.savefig(name+'.png',dpi=160,facecolor='white')
    fig.savefig('/tmp/'+name+'.png',dpi=92,facecolor='white')
def heading(f,t,s):
    f.text(.055,.947,'OSPREY     /     A07                                      CFD     •     14 m/s     •     8°     •     y = 600 mm',fontsize=10,color=green,weight='bold')
    f.text(.055,.883,t,fontsize=21,weight='bold')
    f.text(.055,.838,s,color=slate,fontsize=11)
def decor(ax):
    ax.grid(axis='y',color=light,lw=.7)
    ax.tick_params(length=0,pad=6)
def lines(ax,seg,style='-',color=ink,width=1.2):
    ax.add_collection(LineCollection(seg,colors=color,linewidths=width,linestyles=style,zorder=4))
stl=section(600);cad=native(600)
mesh=np.load('Wall1/grid.npy')
f=plt.figure(figsize=(12,8))
heading(f,'Where the two lift estimates diverge','A section of the outer wing shows the largest pressure difference near the leading edge.')
ax=f.add_axes([.085,.56,.86,.21])
lines(ax,stl,color=rust,width=1.8);lines(ax,cad,color=green,width=1.5)
ax.set_xlim(6,231);ax.set_ylim(-13,20);ax.set_aspect('equal');ax.set_yticks([-10,0,10]);ax.set_ylabel('Height (mm)');ax.set_xlabel('Aircraft x (mm)');decor(ax)
ax.text(.09,1.08,'Stored CFD surface',color=rust,transform=ax.transAxes,weight='bold')
ax.text(.33,1.08,'Original design equation',color=green,transform=ax.transAxes,weight='bold')
ax=f.add_axes([.085,.127,.53,.296]);decor(ax)
ax.set_title('Pressure difference across the section',loc='left',fontsize=12,weight='bold',pad=15)
ax.axvspan(0,.25,color='#f6ede5',zorder=-1)
for seq,color,label in [(sample_foam('Wall1'),green,'Body-fitted SST'),(sample_lbm('6_base_0_1_8_600_30T.npz'),rust,'6 mm lattice')]:
    x,a,b=seq
    ax.plot(x,b-a,c=color,lw=2.1,label=label,marker='o' if color==rust else None,ms=3)
ax.set(xlim=(0,1),ylim=(-.2,3.05),xticks=np.arange(0,1.01,.25),xlabel='Position along chord',ylabel='Lower Cp − upper Cp')
ax.xaxis.set_major_formatter(PercentFormatter(1));ax.legend(loc='upper right',frameon=False)
ax=f.add_axes([.694,.127,.249,.296]);decor(ax)
ax.set_title('Section lift coefficient',loc='left',fontsize=12,weight='bold',pad=15)
a=[np.load('raw/6_base_0_1_8_600_30T.npz')['avg'][1],np.loadtxt('Wall0/postProcessing/loads/0/coefficient.dat')[-50:,3].mean(),np.loadtxt('Wall1/postProcessing/loads/0/coefficient.dat')[-50:,3].mean()]
bars=ax.bar([0,1,2],a,width=.6,color=[rust,'#589a93',green])
ax.set(ylim=(0,1),xticks=[0,1,2],xticklabels=['6 mm\nlattice','Coarser\nfitted','Finer\nfitted'])
ax.bar_label(bars,fmt='%.3f',padding=4,weight='bold')
f.text(.055,.026,'The lattice samples lie in the closest fluid cells. SST uses wall pressure. Geometry, mesh, flow model and boundaries differ.',fontsize=9.5,color=slate)
save(f,'lift')
f=plt.figure(figsize=(12,7.4))
heading(f,'Local resolution at the leading edge','Both views show the same physical area. The body-fitted grid follows the design equation.')
for i,(name,p) in enumerate([('6 mm Cartesian lattice',.06),('Graded OpenFOAM mesh',.535)]):
    ax=f.add_axes([p,.235,.41,.47])
    ax.set_title(name,fontsize=13,loc='left',weight='bold',pad=15)
    ax.set(xlim=(4,35),ylim=(-11,11),aspect='equal',xlabel='Aircraft x (mm)')
    if i==0:
        ax.set_ylabel('Height (mm)')
        dat=np.load('raw/6_base_0_1_8_600_30T.npz');x,z=np.meshgrid(dat['x'],dat['z'])
        for a in np.arange(-12,42,6):
            ax.axvline(a,color=light,lw=1);ax.axhline(a,color=light,lw=1)
        ax.scatter(x,z,s=25,c=np.where(dat['solid'].ravel(),rust,ink),zorder=3)
        lines(ax,stl,color=rust,width=2)
    else:
        for paths in (mesh,mesh.transpose(1,0,2)):
            ax.add_collection(LineCollection(paths,colors='#69929d',linewidths=.6))
        lines(ax,cad,color=ink,width=1.7)
    for spine in ax.spines.values():spine.set_visible(True)
f.text(.06,.104,'4.3 cell widths across maximum thickness',fontsize=11,weight='bold',color=rust)
f.text(.06,.065,'Orange points are classified as solid.',color=slate)
f.text(.535,.104,'0.107 mm shortest surface edge',fontsize=11,weight='bold',color=green)
f.text(.535,.065,'First layer thickness is approximately 0.020 mm.',color=slate)
save(f,'mesh')
f=plt.figure(figsize=(12,6.3))
heading(f,'The 1.5 mm lattice recovers much of the lift','Same analytic wing section and flow model. Smaller cells also shorten the time step and change wall sampling.')
ax=f.add_axes([.078,.235,.55,.485]);decor(ax)
ax.set_title('Section lift over 10 chord transit times',loc='left',weight='bold',fontsize=12,pad=13)
ax.set_xlim(0,10);ax.set_ylim(0,1.15)
ax.set_xlabel('Chord transit times  (Ut / c)');ax.set_ylabel('Section lift coefficient')
ax.axvspan(5,10,fc='#e8f3f2',zorder=-2);ax.text(7.5,1.04,'Mean calculated here',ha='center',color=green,fontsize=10)
ax.set_yticks([0,.2,.4,.6,.8,1])
A=[]
for dx,color in [(6,rust),(3,blue),(1.5,green)]:
    t,d,l,_=np.load(f'raw/{dx}_native_0_1_8_600.npy').T
    r=t>5
    A.append([dx,l[r].mean(),d[r].mean(),100*abs(l[t>7.5].mean()-l[r&(t<=7.5)].mean())/abs(l[r].mean())])
    step=.25
    edges=np.arange(0,10.01,step)
    y=np.histogram(t,edges,weights=l)[0]/np.histogram(t,edges)[0]
    ax.plot(edges[1:]-step/2,y,c=color,lw=2.3,label=f'{dx} mm')
ax.legend(loc='lower left',ncol=3,frameon=False,fontsize=10)
ax=f.add_axes([.68,.225,.275,.49]);ax.axis('off')
ax.text(0,1.05,'Mean loads and lift drift',fontsize=12,weight='bold')
for i,label in enumerate(['Grid','Lift','Drag','Drift']):
    ax.text([0,.407,.68,.99][i],.86,label,ha='right' if i else 'left',c=slate,weight='bold')
for k,((dx,l,d,v),color) in enumerate(zip(A,[rust,blue,green])):
    for i,label in enumerate([f'{dx} mm',f'{l:.3f}',f'{d:.3f}',f'{v:.2f}%']):
        ax.text([0,.407,.68,.99][i],.71-k*.15,label,ha='right' if i else 'left',color=color if i==0 else ink,weight='bold' if i<2 else 'normal')
ax.text(0,.10,'Fitted mesh comparison\nLift 0.792     Drag 0.037',fontsize=11,linespacing=1.6,color=slate)
f.text(.055,.07,'Lines average 0.25 transit intervals. Table values use all samples after transit 5. Lift drift compares transits 5–7.5 and 7.5–10.',color=slate,fontsize=9.7)
f.text(.055,.029,'The fitted mesh uses a different solver and turbulence model. These section results cannot be scaled directly to aircraft forces.',color=slate,fontsize=9.7)
save(f,'resolution')
