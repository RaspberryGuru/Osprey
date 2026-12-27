import matplotlib.pyplot as plt,numpy as np
from pathlib import Path
fig,axs=plt.subplots(2,2,figsize=(11,7),layout='constrained')
for col,names in enumerate([['W12','W16','W20','LW12','LW16','LW20'],['Base12','Round12','Root12','Tip12']]):
 for row,(j,label,ref) in enumerate([(3,'Lift coefficient',.70684),(1,'Drag coefficient',.03229)]):
  ax=axs[row,col]
  for i,n in enumerate(names):
   a=np.loadtxt(next(Path(n).glob('postProcessing/loads/*/coefficient.dat')))
   ax.plot(a[20:,0],a[20:,j],label=n,color=['#165a89','#ce5919','#17886e','#9654be'][i% (3 if col==0 else 4)],ls='--' if n.startswith('L') else '-')
  if col==0:ax.axhline(ref,color='gray',ls=':',label='Lifting line')
  elif row==0:ax.axhline(37.33/47.78676,color='gray',ls=':',label='Level flight target')
  ax.set_ylabel(label);ax.grid(alpha=.18)
  if row:ax.set_xlabel('Solver iteration')
  else:ax.set_title(['Wing   /   scheme switch at 160','H-tail   /   cumulative changes'][col]);ax.legend(ncol=3,fontsize=8,loc='upper center',bbox_to_anchor=(.5,-.1))
fig.suptitle('Osprey   •   14 m/s, 6°   |   First 20 iterations omitted',fontsize=15)
fig.savefig('histories.png',dpi=155)
