import numpy as np,matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from summarize import data,read,cases,Q,load,slope
from shapes import shifts
from pathlib import Path
from matplotlib.ticker import FuncFormatter
colors=['#162e43','#c75b28','#147b81','#5852a3']; ink=colors[0]
names=['A07','C1','C2','C3']
def clean(ax):
 ax.spines[['top','right','left','bottom']].set_visible(False);ax.set_axisbelow(True)
 ax.grid(color='#dee6ed',lw=.65);ax.tick_params(length=0,labelsize=9,pad=6,colors=ink)
def header(fig,title,note):
 fig.text(.042,.918,title,fontsize=18,weight='bold',color=ink)
 fig.text(.042,.86,note,fontsize=11,color='#4d6274')
def chart():
 fig=plt.figure(figsize=(13.1,6.4));spec=fig.add_gridspec(2,2,left=.075,right=.97,top=.75,bottom=.16,wspace=.24,hspace=.54,width_ratios=[1.14,1])
 ax=fig.add_subplot(spec[:,0]);aa=fig.add_subplot(spec[0,1]);ab=fig.add_subplot(spec[1,1])
 g=data('generation1.csv')
 header(fig,'Osprey   /   First generation','8,192 outer-wing variants     •     5,123 passed the bore clearance screen     •     3 selected for CFD')
 for a in [ax,aa,ab]:clean(a)
 ax.set_title('Wing drag estimate vs. A07',loc='left',weight='bold',color=ink,fontsize=12)
 for i in [-1,0,1,2]:
  r=[x for x in g if (int(x['cluster']) if x['eligible']=='1' else -1)==i]
  def col(k):return np.array([float(x[k]) for x in r])
  base=1.78508016
  ax.scatter(col('alpha'),1000*(col('wing_N')-base),s=7,alpha=.32 if i!=-1 else .43,c=colors[i+1] if i>=0 else '#c5cdd2',lw=0)
 ax.axhline(0,ls=':',c=ink,lw=1);ax.set_ylabel('Change in wing drag (mN)');ax.set_xlabel('Lifting-line angle of attack (°)')
 ax.set_ylim(bottom=-15)
 ax.scatter(7.88849,0,s=80,c=ink,marker='D',edgecolor='white',zorder=4)
 for i,(n,c) in enumerate(cases.items()):
  if i:
   a=float(g[c['index']]['alpha']);v=1000*c['predicted_dD']
   ax.scatter(a,v,c=colors[i],edgecolor='white',lw=1.3,s=135,zorder=4,marker='D')
  yy=np.linspace(.49,.9,175);dc,tw=shifts(yy,c['p'])
  aa.plot(yy*1000,(260-70*yy/.9)*(1+dc),color=colors[i],lw=2)
  ab.plot(yy*1000,2*yy/.9+tw,color=colors[i],lw=2)
 aa.set_title('Reference chord (mm)',loc='left',weight='bold',color=ink,fontsize=12)
 ab.set_title('Washout (°)',loc='left',weight='bold',color=ink,fontsize=12)
 ab.set_xlabel('Distance from centreline (mm)')
 for a in [aa,ab]:
  a.set_xlim(490,905);a.set_xticks([503,600,670,775,850,900]);a.axvline(775,ls=':',color='#728394')
 fig.legend([Line2D([],[],c=c,lw=3) for c in colors+['#c5cdd2']],names+['Rejected'],loc='upper right',bbox_to_anchor=(.967,.971),frameon=False,ncol=5,fontsize=9)
 fig.text(.04,.035,'Diamonds mark selected designs and the A07 control. The wing model omits the curved tip cap. The dotted vertical line marks the spar end.',color='#48627a',fontsize=10)
 fig.savefig('Search.png',dpi=160)
def outcome():
 r=data('transient.csv');f=data('fine.csv')
 fig,(a,b)=plt.subplots(1,2,figsize=(13,5.65),gridspec_kw={'width_ratios':[1.22,1]})
 fig.subplots_adjust(left=.079,right=.965,bottom=.22,top=.72,wspace=.25)
 header(fig,'Osprey   /   One second of airflow','14 m/s    •    37.33 N comparison load    •    Fixed elevator    •    Lower drag is better')
 for ax in [a,b]:clean(ax)
 a.set_title('Transient force history',loc='left',weight='bold',color=ink,fontsize=12)
 b.set_title('Change in drag vs. A07',loc='left',weight='bold',color=ink,fontsize=12)
 for i,n in enumerate(cases):
  t,d,l,m=read(Path(n+'T')).T
  dm=d+(load-l)*slope(8)
  a.plot(t,dm,c=colors[i],lw=1.65,label=names[i])
  if i:
   x=[cases[n]['predicted_dD'],float(r[i]['delta_adjusted_N']),float(f[i]['delta_adjusted_N'])]
   for j,(label,marker) in enumerate(zip(['Wing estimate','1 s CFD','Finer steady CFD'],['x','o','D'])):
    b.scatter(1000*x[j],4-i+.16*(1-j),color=colors[i],marker=marker,s=60)
 a.axvspan(.6,1,alpha=.075,color=colors[2]);a.set_xlim(0,1)
 a.set_xlabel('Simulated time (s)');a.set_ylabel('Lift-adjusted drag (N)')
 a.legend(frameon=False,ncol=4,fontsize=9,loc='lower right')
 b.axvline(0,color=ink,ls=':',lw=1.1);b.set_yticks([3,2,1],names[1:]);b.set_ylim(.45,3.8)
 b.set_xlabel('Lift-adjusted difference (mN)');b.margins(x=.14)
 b.legend([Line2D([],[],color=ink,marker=m,ls='') for m in ['x','o','D']],['Wing estimate','1 s CFD','Finer steady CFD'],loc='upper center',bbox_to_anchor=(.5,1.02),frameon=False,ncol=3,fontsize=8)
 fig.text(.04,.044,'Shading marks the final 0.4 s used for averages. Drag is corrected using A07 lift slopes. The finer check changes mesh and solver together.',fontsize=10,color='#48627a')
 fig.savefig('Results.png',dpi=160)
if __name__=='__main__':
 chart()
 if Path('transient.csv').exists():outcome()
