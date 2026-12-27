from mass import devices
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
fig,ax=plt.subplots(figsize=(14,5.6),facecolor='#f1f6f9')
ax.set_aspect('equal');ax.axis('off');ax.set_xlim(-348,348);ax.set_ylim(-145,141)
def rect(x,y,l,w,c):
 ax.add_patch(FancyBboxPatch((x-l/2,y-w/2),l,w,boxstyle='round,pad=0,rounding_size=4',fc=c,ec='none'))
def txt(x,y,s,c='#18354b',size=12,ha='center'):
 ax.text(x,y,s,ha=ha,va='center',fontsize=size,color=c,weight='bold')
txt(-320,121,'A02    /    Service bay from below',size=19,ha='left')
rect(0,0,644,196,'#203c50');rect(0,0,638,174,'#d8e5ec');rect(-207,0,3,165,'#243643')
for (n,m,(x,y,z),(l,w,h),c),label in zip(devices,['6S main battery','DC–DC','Backup','ELRS','Pi 5','FC','KU5P FPGA']):
 y=-y
 rect(x,y,l+6,w+6,'#617484');rect(x,y,l,w,'#'+c)
 txt(x,y,label,'white' if n not in ['Main_Battery_6S','Emergency_Battery'] else '#273545',9 if l<80 else 12)
txt(-320,-119,'←  NOSE     /     638 × 174 mm clear opening',size=11,ha='left')
txt(320,-119,'Bodies only  ·  Harnesses excluded',size=10,ha='right')
plt.tight_layout();plt.savefig('Access.png',dpi=135)
