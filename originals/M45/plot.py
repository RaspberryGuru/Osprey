import matplotlib.pyplot as plt
from assess import *
data=list(csv.DictReader(open('results.csv')))
fig,ax=plt.subplots(2,2,figsize=(11,7),layout='constrained')
for name,color in [('Round','#145c8b'),('Both','#d36218')]:
 rows=[r for r in data if r['shape']==name]
 x=[int(r['grid']) for r in rows]
 for a,key in zip(ax.flat,['drag','lift','Cm']):
  a.plot(x,[float(r[key]) for r in rows],'-o',color=color,label=name)
  a.set_xticks([8,10,12],['2.93','2.34','1.95'])
  a.set_xlabel('Nominal tail cell size (mm)')
ax[0,1].axhline(37.33,color='gray',ls=':',label='Weight')
ax[0,0].legend()
for k in [1,2,4]:
 d=np.loadtxt('T%d/postProcessing/loads/0/coefficient.dat'%k)
 ax[1,1].plot(d[:,0]*1000,d[:,1]*Q,label=f'{k*10} µs')
ax[1,1].legend()
ax[1,1].set_xlabel('Time after solver change (ms)')
for a,label in zip(ax.flat,['Drag (N)','Lift (N)','Pitch coefficient','Startup drag (N) • diagnostic only']):
 a.set_ylabel(label);a.grid(alpha=.22)
fig.suptitle('Osprey M4.5    /    Tail and wake refinement    •    14 m/s, 9°')
fig.savefig('comparison.png',dpi=155)
