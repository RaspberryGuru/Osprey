import matplotlib.pyplot as plt
from assess import *
rows=list(csv.DictReader(open('forces.csv')))
fig,ax=plt.subplots(2,2,figsize=(11,7),layout='constrained')
colors={'Round':'#245783','Both':'#d36a19','Linear':'#08786e','Mid':'#8058a5'}
for row in rows:
 name=row['case'];shape=row['shape']
 if row['alpha']!='9':continue
 n=int(row['grid'])
 a=np.loadtxt(next(Path(name).glob('postProcessing/loads/*/coefficient.dat')))
 color=colors[shape]
 if n==10:
  for axis,j,k in [(ax[0,0],1,Q),(ax[1,0],5,1)]:
   axis.plot(a[30:,0],a[30:,j]*k,label=shape,color=color)
 if shape=='Mid':continue
 for axis,key in [(ax[0,1],'drag'),(ax[1,1],'lift')]:
  axis.scatter(n,float(row[key]),color=color,marker='o' if row['stable']=='True' else 'x',s=50)
for shape in ['Round','Both','Linear']:
 subset=sorted((int(r['grid']),r) for r in rows if r['shape']==shape and r['alpha']=='9')
 for axis,key in [(ax[0,1],'drag'),(ax[1,1],'lift')]:
  axis.plot([n for n,r in subset],[float(r[key]) for n,r in subset],color=colors[shape],lw=1)
ax[1,1].axhline(weight,ls=':',color='gray')
for axis,label in zip(ax.flat,['Drag (N)','Drag (N)','Pitch coefficient','Lift (N)']):
 axis.set_ylabel(label);axis.grid(alpha=.2)
for axis in ax[:,1]:
 axis.set_xticks([8,10,12,14,16],['11.72','9.38','7.81','6.70','5.86'])
ax[0,0].set_title('Medium grid  /  first 30 iterations omitted')
ax[0,1].set_title('Final windows  /  × indicates failed drift check')
ax[0,0].legend(ncol=2,fontsize=8)
ax[1,0].set_xlabel('Iteration  •  Linear restarts Round at 320')
ax[1,1].set_xlabel('Pre-layer cell size (mm), finer to right')
fig.suptitle('Osprey   /   H-tail     •     14 m/s, 9°     •     Linear = higher-order baseline')
fig.savefig('comparison.png',dpi=155)
