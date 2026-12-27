from check import hist,meta,base,np
import matplotlib.pyplot as plt
from matplotlib.ticker import MultipleLocator
navy='#123249';teal='#007d72';orange='#b6461a';muted='#486577'
plt.rcParams.update({'font.family':'DejaVu Sans','axes.spines.top':False,'axes.spines.right':False,'axes.spines.left':False,'axes.spines.bottom':False,'xtick.major.size':0,'ytick.major.size':0,'text.color':navy,'xtick.color':muted,'ytick.color':muted,'font.size':10})
fig=plt.figure(figsize=(12,8),facecolor='white')
def label(x,y,s,size,color=navy,weight='normal',**kw):fig.text(x,y,s,fontsize=size,fontweight=weight,color=color,**kw)
label(.064,.947,'OSPREY    /    A07       •       8 mm grid       •       14 m/s       •       8°       •       RTX PRO 6000 Blackwell',11,teal,'bold')
label(.064,.877,'Halving the timestep left a large force discrepancy',21,navy,'bold')
label(.064,.833,'Each line averages every step in successive 5 ms intervals. The shaded region is the final 0.4 s used for scoring.',11,muted)
for x,txt,c in [(.065,'31.43 µs',teal),(.21,'15.71 µs',orange),(.355,'OpenFOAM mean',navy)]:
 fig.add_artist(plt.Line2D([x,x+.025],[.79,.79],lw=2.2,color=c,ls='--' if c==navy else '-'))
 label(x+.032,.784,txt,10,c,'bold')
for i,title in enumerate(['Lift (N)','Drag (N)']):
 x=.073+i*.474
 ax=fig.add_axes([x,.515,.406,.198])
 label(x,.731,title,13,navy,'bold')
 ax.axvspan(.6,1,color='#e8f0f4')
 ax.grid(axis='y',alpha=.25)
 ax.axhline(meta['cases']['baseline']['reference'][1-i],color=navy,ls='--',lw=1.6)
 for (k,h),color in zip(hist.items(),[teal,orange]):
  edges=np.arange(10,201)/200
  idx=np.searchsorted(h[:,0],edges,side='right')
  means=[a.mean() for a in np.split(h[idx[0]:,2-i],idx[1:-1]-idx[0])]
  ax.plot((edges[1:]+edges[:-1])/2,means,color=color,lw=1.45)
 ax.set(xlim=(.05,1),ylim=[(0,42),(7,20)][i])
 ax.yaxis.set_major_locator(MultipleLocator([10,3][i]))
 ax.set_xlabel('Simulated time (s)',color=muted)
label(.064,.399,'The lift reading alternates between adjacent steps',16,navy,'bold')
label(.064,.358,'Dots show the last 24 samples of each run. The line connects the recorded values. Each panel has the same lift scale.',10.5,muted)
for j,((k,h),color) in enumerate(zip(hist.items(),[teal,orange])):
 x=.073+j*.474
 ax=fig.add_axes([x,.134,.406,.146])
 label(x,.299,['31.43 µs','15.71 µs'][j]+'   /   Lift (N)',11,color,'bold')
 y=h[-24:,2]
 print(k,y.min(),y.max())
 ax.grid(axis='y',alpha=.25)
 ax.plot(range(1,25),y,marker='o',markersize=4,lw=1.25,color=color)
 ax.set(xlim=(.45,24.55),ylim=(-2,25),xticks=[1,4,8,12,16,20,24],yticks=[0,5,10,15,20])
 ax.set_xlabel('Sample within final 24 steps',color=muted)
label(.064,.035,'Both runs passed the drift test. Neither passed the force comparison against OpenFOAM, which is itself a numerical reference.',10,muted)
fig.savefig(base/'A07-paired.png',dpi=180)
