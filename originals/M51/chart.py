from check import *
import matplotlib.pyplot as plt
from matplotlib.ticker import MultipleLocator
navy='#113047';teal='#008175';orange='#bf561d';muted='#486577'
plt.rcParams.update({'font.family':'DejaVu Sans','axes.spines.top':False,'axes.spines.right':False,'axes.spines.left':False,'axes.spines.bottom':False,'xtick.major.size':0,'ytick.major.size':0,'text.color':navy,'xtick.color':muted,'ytick.color':muted,'font.size':10})
fig=plt.figure(figsize=(12,8.6),facecolor='white')
def label(x,y,s,size,color=navy,weight='normal',**kw):fig.text(x,y,s,fontsize=size,fontweight=weight,color=color,**kw)
label(.066,.949,'OSPREY    /    A07       •       Mesh comparison       •       15.71 µs per step       •       14 m/s       •       8°',11,teal,'bold')
label(.066,.886,'Refinement reduced oscillations but left lift almost unchanged',19,navy,'bold')
label(.066,.848,'The upper charts average every 5 ms. Shading marks the 0.4 s scoring interval. Both runs use the same timestep.',11,muted)
for x,txt,c in [(.068,'8 mm',orange),(.188,'6 mm',teal),(.308,'OpenFOAM reference',navy)]:
 fig.add_artist(plt.Line2D([x,x+.024],[.805,.805],lw=2.2,color=c,ls='--' if c==navy else '-'))
 label(x+.032,.799,txt,10,c,'bold')
for i,title in enumerate(['Lift (N)','Drag (N)']):
 x=.078+i*.472
 ax=fig.add_axes([x,.532,.400,.180])
 label(x,.729,title,13,navy,'bold')
 ax.axvspan(.6,1,color='#e8f0f4');ax.grid(axis='y',alpha=.25)
 ax.axhline(meta['cases']['baseline']['reference'][1-i],color=navy,ls='--',lw=1.6)
 for k,color in [('half_dt',orange),('grid6',teal)]:
  h=hist[k];edges=np.arange(10,201)/200
  idx=np.searchsorted(h[:,0],edges,side='right')
  means=[a.mean() for a in np.split(h[idx[0]:,2-i],idx[1:-1]-idx[0])]
  ax.plot((edges[1:]+edges[:-1])/2,means,color=color,lw=1.55)
 ax.set(xlim=(.05,1),ylim=[(0,42),(7,20)][i])
 ax.yaxis.set_major_locator(MultipleLocator([10,3][i]))
 ax.set_xlabel('Simulated time (s)',color=muted)
label(.066,.421,'Odd and even steps still disagree',16,navy,'bold')
label(.066,.384,'The curves show the RMS difference between consecutive odd and even readings in 10 ms intervals.',10.5,muted)
for j in range(2):
 x=.078+j*.472
 ax=fig.add_axes([x,.159,.400,.156])
 label(x,.332,['Lift difference (N)','Drag difference (N)'][j],12,navy,'bold')
 ax.grid(axis='y',alpha=.25)
 for k,color in [('half_dt',orange),('grid6',teal)]:
  pairs=hist[k].reshape(-1,2,4); t=pairs[:,:,0].mean(1)
  y=(pairs[:,0,2-j]-pairs[:,1,2-j])**2
  bins=np.arange(60,101)/100
  v=np.array([np.sqrt(y[(t>a)&(t<=b)].mean()) for a,b in zip(bins[:-1],bins[1:])])
  ax.plot(bins[:-1]+.005,v,color=color,lw=1.8)
 ax.set(xlim=(.6,1),ylim=(0,28),xticks=[.6,.7,.8,.9,1],yticks=[0,5,10,15,20,25])
 ax.set_xlabel('Simulated time (s)',color=muted)
label(.066,.061,'RMS difference over the scoring interval     •     Lift   10.88 → 4.62 N      •      Drag   13.06 → 8.35 N',11,teal,'bold')
label(.066,.027,'All 63,638 force samples per case were checked. OpenFOAM is a numerical comparison, not a wind-tunnel measurement.',9.5,muted)
fig.savefig(base/'A07-grid.png',dpi=170)
