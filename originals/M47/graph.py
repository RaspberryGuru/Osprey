import csv,numpy as np,matplotlib.pyplot as plt
from matplotlib.ticker import FormatStrFormatter
m={(r['shape'],int(r['grid'])):r for r in csv.DictReader(open('matched.csv'))}
fig,(a,b)=plt.subplots(1,2,figsize=(12,5.2),gridspec_kw={'width_ratios':[1.3,1]})
fig.subplots_adjust(left=.105,right=.965,bottom=.22,top=.72,wspace=.34)
ink='#14314a'
fig.text(.038,.90,'Osprey   /   Cruise drag at equal lift',weight='bold',size=18,color=ink)
fig.text(.038,.82,'14 m/s     •     37.33 N lift     •     Fixed elevator     •     Interpolation between 6° and 9°',size=11,color='#426079')
for ax in (a,b):
 ax.spines[['top','left','right']].set_visible(False);ax.spines['bottom'].set_color('#afbdc6')
 ax.set_axisbelow(True);ax.grid(axis='x',c='#dae4eb');ax.tick_params(length=0,pad=8,labelsize=10,colors=ink)
 ax.xaxis.set_major_formatter(FormatStrFormatter('%.2f'))
def pair(ax,i,x1,x2):
 ax.plot([x1,x2],[i+.07,i-.07],c='#aebdca',lw=2)
 ax.plot(x1,i+.07,'o',color='#217b86',ms=8)
 ax.plot(x2,i-.07,'D',color='#d05d26',ms=7)
def value(n,g):return float(m[n,g]['drag'])
a.set_title('Drag (N)',loc='left',color=ink,weight='bold',fontsize=12)
for i,n in enumerate(['R50','A07','H60','A06']):pair(a,i,value(n,8),value(n,10))
a.set_yticks(range(4),['R50','A07','H60','A06']);a.set_ylim(-.45,3.45);a.margins(x=.12)
b.set_title('Change in drag (N)',loc='left',color=ink,weight='bold',fontsize=12)
b.axvline(0,c=ink,linewidth=1)
for i,(t,r) in enumerate([('R50','A07'),('A07','H60'),('A07','A06')]):
 pair(b,i,*[value(t,g)-value(r,g) for g in (8,10)])
b.set_yticks(range(3),['R50 − A07','A07 − H60','A07 − A06']);b.set_ylim(-.36,2.36);b.margins(x=.15)
fig.legend(a.lines[1:3],['Coarse grid','Refined grid'],ncol=2,frameon=False,loc='upper right',bbox_to_anchor=(.974,.964))
fig.text(.04,.04,'Lower drag is better. The lines connect grid estimates for each comparison. R50 is A07 with a 50 mm rolling-ball blend.',size=10,color=ink)
fig.savefig('Drag.png',dpi=160)
