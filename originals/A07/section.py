import matplotlib.pyplot as plt, numpy as np,json
from matplotlib.collections import LineCollection
fig,ax=plt.subplots(figsize=(12,5.8),facecolor='#f4f8fb')
fig.subplots_adjust(left=.02,right=.98,top=.91,bottom=.04)
ax.set_aspect('equal')
ax.axis('off')
ax.set_xlim(-213,213);ax.set_ylim(-208,-2)
for g,points in json.load(open('profiles.json')).items():
 col={'roof':'#167b83','shell':'#315b84','bay':'#cc552a','spar':'#172d43'}[g]
 ax.add_collection(LineCollection(points,color=col,linewidth=1.8,capstyle='round'))
 if g=='spar':ax.fill_between([-215,215],-63,-49,color=col)
 if g=='bay':ax.fill_between([-19,19],-88,-68,color=col,alpha=.14)
def note(txt,xy,end,col):
 ax.annotate(txt,xy,end,ha='center',va='center',fontsize=11,color=col,weight='bold',arrowprops=dict(arrowstyle='-',color=col,lw=1.15))
note('Wing centre and roof',(-49,-33),(-125,-12),'#167b83')
note('Main carbon spar',(140,-53),(142,-16),'#172d43')
note('Pod seam',(-132,-84),(-179,-119),'#315b84')
note('Open-top tub',(-82,-160),(-145,-173),'#315b84')
note('Flight controller',(0,-82),(-24,-135),'#cc552a')
ax.plot([31,31],[-63,-68],color='#cc552a',lw=2)
ax.plot([21,34],[-68,-68],color='#cc552a')
note('5 mm gap',(31,-66),(55,-114),'#cc552a')
fig.text(.04,.94,'OSPREY    /    A07      •      SECTION AT MAIN SPAR     /     X = 74 mm',color='#244763',size=12,weight='bold')
fig.savefig('Section.png',dpi=160)
