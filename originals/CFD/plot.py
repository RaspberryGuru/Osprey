import numpy as np
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator
fig,axes=plt.subplots(2,2,figsize=(13,8),facecolor='#f4f7f9')
fig.subplots_adjust(top=.82,bottom=.12,left=.08,right=.96,hspace=.48,wspace=.28)
fig.text(.075,.925,'Osprey   /   Cruise CFD',fontsize=23,color='#102f44',weight='bold')
fig.text(.075,.874,'14 m/s    •    6° incidence    •    45° camera tilt for A04    •    Steady RANS screening',fontsize=12,color='#496477')
def get(n):return np.loadtxt(next(Path(n).glob('postProcessing/loads/*/coefficient.dat')),ndmin=2)
def mean(n,col):return get(n)[-20:,col].mean()
colors=['#0b7d81','#e77f40']
for ax in axes.flat:
 ax.set_facecolor('#f4f7f9');ax.spines[:].set_visible(False);ax.tick_params(colors='#405d73',length=0,pad=7);ax.grid(axis='y',color='#dce3e7');ax.set_axisbelow(True)
for ax,col,title in zip(axes[0],[1,3],['Drag at fixed incidence  ·  N','Lift at fixed incidence  ·  N']):
 for i,ns in enumerate([['AH24','BH24','NH24'],['AV24','resume','NV24']]):
  vals=np.array([mean(n,col) for n in ns])*47.78676
  rect=ax.bar(np.arange(3)+.32*(i-.5),vals,width=.29,color=colors[i],label=['H-tail','Inverted V'][i])
  ax.bar_label(rect,fmt='%.2f',padding=4,color='#163447',fontsize=10)
 ax.set_xticks(range(3),['A03 fixed','A04 belly','A04 nose']);ax.set_ylim(0,13 if col==1 else 42);ax.set_title(title,loc='left',fontsize=13,color='#12364b',weight='bold')
axes[0,0].legend(ncols=2,frameon=False,loc='upper center')
axes[0,1].axhline(37.327,ls='--',color='#6a7b8c')
axes[0,1].text(.9,38.1,'A04 belly weight',color='#425a73',fontsize=9)
for ax,ns,names,title in [(axes[1,0],['BV16','BV20','resume'],['11.7 mm','9.4 mm','7.8 mm'],'Grid sensitivity  ·  belly V drag coefficient'),(axes[1,1],['resume','high','FV24'],['Upwind','Linear upwind','Long taper, upwind'],'Scheme and geometry  ·  drag coefficient')]:
 for n,k,c in zip(ns,names,['#0b7d81','#e77f40','#574c9f']):
  v=get(n);s=v[:,0]>=101;ax.plot(v[s,0],v[s,1],color=c,label=k,lw=2)
 ax.set_xlabel('SIMPLE iteration',color='#425a73');ax.set_title(title,loc='left',fontsize=13,color='#12364b',weight='bold');ax.legend(fontsize=9,frameon=False,loc='best');ax.yaxis.set_major_locator(MaxNLocator(5))
fig.savefig('comparison.png',dpi=150)
