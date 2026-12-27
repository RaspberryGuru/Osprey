from grid import *
def show(path=None):
 import matplotlib.pyplot as plt
 from matplotlib.patches import Rectangle,Patch
 from matplotlib.collections import PolyCollection
 ink='#163146'
 colors=['#f2f5f9','#dae7f4','#9ec6de','#4dbcae']
 fig,axes=plt.subplots(1,2,figsize=(12,5.4),gridspec_kw={'width_ratios':[1.2,1]})
 fig.subplots_adjust(top=.79,left=.03,right=.98,bottom=.17,wspace=.07)
 fig.text(.04,.915,'Osprey A07    /    FP64 refinement layout',fontsize=19,weight='bold',color=ink)
 fig.text(.04,.858,'Top view mirrored about the centreline. The solver computes one half of the aircraft at zero sideslip.',color=ink,fontsize=11)
 f=levels(2,3)[-1]
 mask=f.mask.any(axis=0)
 mask=np.vstack((mask[::-1],mask))
 b=[f.lo[0]/1000,f.hi[0]/1000,-f.hi[1]/1000,f.hi[1]/1000]
 with np.load(ROOT/'surface.npz') as data:
    tri=data['xyz'][data['faces']][:,:,:2]
    tri=tri[tri[:,:,1].max(1)>=0]
 for i,ax in enumerate(axes):
    ax.set_aspect('equal')
    ax.set_axis_off()
    if i==0:
        for xy,w,h,c in [((-3.6,-4.68),9.648,9.36,colors[0]),((-.96,-1.32),2.496,2.64,colors[1]),((-.744,-1.092),1.944,2.184,colors[2])]:
            ax.add_patch(Rectangle(xy,w,h,fc=c,ec='#b9c9d6',lw=.75))
        ax.add_patch(Rectangle((-2.4,-3.12),6.432,6.24,fill=False,ec='#496882',ls='--',lw=1))
        ax.text(-3.26,3.85,'3×    9.648 × 9.360 m',color=ink,fontsize=10)
        ax.text(-2.09,2.34,'2×    6.432 × 6.240 m',color=ink,fontsize=10)
        ax.set(xlim=(-3.65,6.1),ylim=(-4.72,4.72))
    else:
        ax.set_facecolor('white')
        ax.add_patch(Rectangle((-.744,-1.092),1.944,2.184,fc=colors[2]))
        ax.set(xlim=(-.744,1.20),ylim=(-1.092,1.092))
    from matplotlib.colors import ListedColormap
    ax.imshow(np.ma.masked_where(~mask,mask),extent=b,origin='lower',cmap=ListedColormap([colors[3]]),interpolation='nearest',zorder=2)
    for side in [1,-1]:
        ax.add_collection(PolyCollection(tri*[1,side],facecolors=ink,edgecolors=ink,lw=.06,zorder=3))
    if i:
        for xy,at,lab in [((.13,.865),(.58,.84),'Wingtip'),((.18,-.12),(.61,-.77),'Wing root'),((.80,.21),(.78,.60),'Tail')]:
            ax.annotate(lab,xy,xytext=at,fontsize=9,weight='bold',color=ink,arrowprops={'arrowstyle':'-','color':'white','lw':1.3},zorder=5)
 fig.legend(handles=[Patch(facecolor=c,label=l) for c,l in zip(colors,['24 mm far field','12 mm transition','6 mm near field','3 mm local refinement'])],loc='lower center',ncol=4,frameon=False,bbox_to_anchor=(.5,.069))
 fig.text(.5,.04,'Projected footprint of the fine case. Each colour shows the smallest active cell spacing along the viewing direction.',ha='center',fontsize=9,color=ink)
 if path:
    fig.savefig(path,dpi=155)
    plt.close(fig)
 else:plt.show()
if __name__=='__main__':show('refinement.png')
