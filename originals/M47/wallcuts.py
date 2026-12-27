from geometry import *
fig,axs=plt.subplots(1,4,figsize=(14,4.95))
fig.subplots_adjust(top=.72,bottom=.19,left=.056,right=.986,wspace=.22)
ink='#14314a'
for i,(ax,end,title) in enumerate(zip(axs,['','8','10','L8'],['Sealed input','Coarse wall','Refined wall','Local refinement'])):
 for name,col in [('A07',ink),('R50','#dd6022')]:
  seg=section(name+end,74)
  ax.add_collection(LineCollection(seg,color=col,linewidth=2,label=name))
  if i:
   valid=seg[(seg[:,:,1].max(1)<-23)&(seg[:,:,1].min(1)>-87)&(seg[:,:,0].min(1)>68)&(seg[:,:,0].max(1)<147)]
   ax.scatter(valid[:,0,0],valid[:,0,1],s=9,c=col)
 ax.set_aspect('equal');ax.set_xlim(73,145);ax.set_ylim(-85,-26)
 ax.set_title(title,fontsize=11,loc='left',color=ink,weight='bold')
 ax.spines[['top','right']].set_visible(False)
 ax.set_xlabel('From centreline (mm)');ax.grid(alpha=.15);ax.set_axisbelow(True)
 ax.tick_params(labelsize=9)
axs[0].set_ylabel('Height in flow model (mm)')
fig.legend(*axs[0].get_legend_handles_labels(),ncol=2,frameon=False,loc='upper right',bbox_to_anchor=(.99,.97))
fig.text(.045,.90,'Osprey   /   How much of the fillet reaches the flow mesh?',size=17,weight='bold',color=ink)
fig.text(.045,.82,'Main spar section   •   X = 74 mm   •   Starboard lower shoulder   •   Dots mark intersections with triangulated wall edges',size=11,color='#426079')
fig.text(.045,.045,'The flow mesh rounds the original A07 corner as well. The solver sees a smaller change than the input surfaces suggest.',size=10,color=ink)
fig.savefig('WallCuts.png',dpi=150)
