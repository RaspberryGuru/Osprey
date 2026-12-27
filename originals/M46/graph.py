from audit import *
import matplotlib.pyplot as plt
fig,(left,right)=plt.subplots(1,2,figsize=(12,5.6),layout='constrained')
rows=list(csv.DictReader(open('forces.csv')))
for c,n,label in [('#244a7b','A05','A05 · high'),('#c46820','H60','H60 · height control'),('#008071','A06','A06 · integrated')]:
 r=[p for p in rows if p['shape']==n and p['grid']=='8']
 x=[float(p['lift']) for p in r];y=[float(p['drag']) for p in r]
 left.plot(x,y,'o-',c=c,label=label)
 for p in rows:
  if p['shape']==n and p['alpha']=='9':
   right.scatter(float(p['lift']),float(p['drag']),s=75,c=c,marker='o' if p['grid']=='8' else 'D')
   right.annotate(n+(' refined' if p['grid']=='10' else ''),(float(p['lift']),float(p['drag'])),xytext=(0,10),textcoords='offset points',ha='center',color=c,fontsize=9)
for ax in [left,right]:
 ax.grid(alpha=.22);ax.set_xlabel('Lift (N)');ax.set_ylabel('Drag (N)');ax.axvline(weight,ls=':',c='#6b7980');ax.margins(.20,.20)
left.legend(loc='upper left',fontsize=9)
left.set_title('6°, 9°, 11°  /  dotted line at aircraft weight')
right.set_title('9°  /  diamonds show refined meshes')
fig.suptitle('Osprey    •    14 m/s    /    Untrimmed H-tail comparison',size=15)
fig.savefig('drag.png',dpi=155)
