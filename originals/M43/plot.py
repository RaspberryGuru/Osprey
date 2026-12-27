import matplotlib.pyplot as plt
from audit import *
fig,axes=plt.subplots(2,2,figsize=(11,6),sharex=True,layout='constrained')
for col,angle in enumerate([7,11]):
 for name,color in zip(names,['#134479','#dc6725','#01877d','#974d95']):
  f=Path(name+('Hi' if angle==11 else '')+'10/postProcessing/loads/0/coefficient.dat')
  a=np.loadtxt(f)[24:]
  for ax,k in zip(axes[:,col],[3,1]):
   ax.plot(a[:,0],a[:,k]*47.78676,label=name,color=color)
   ax.grid(alpha=.2)
   ax.axvspan(180,200,alpha=.07,color='gray')
 axes[0,col].set_title(f'{angle}° incidence')
 axes[0,col].axhline(target,ls=':',color='black',label='Weight')
 axes[1,col].set_xlabel('Iteration')
axes[0,0].set_ylabel('Lift (N)')
axes[1,0].set_ylabel('Drag (N)')
axes[0,0].legend(ncol=3,fontsize=8)
fig.suptitle('Osprey  /  H-tail    •    14 m/s    •    Last 20 iterations shaded')
fig.savefig('history.png',dpi=145)
