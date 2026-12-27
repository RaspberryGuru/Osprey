"""Zero-centred gauge pressure and integrated pressure-lift maps."""
import numpy as np
from pathlib import Path
from scipy.ndimage import gaussian_filter
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from matplotlib.colors import Normalize
from matplotlib.patches import Rectangle
import sys
navy='#143249'
plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,'axes.spines.left':False,'axes.spines.bottom':False,'text.color':navy,'axes.labelcolor':navy,'axes.edgecolor':'#bcccd2','xtick.color':navy,'ytick.color':navy,'axes.titleweight':'bold','axes.titlelocation':'left','grid.color':'#dae4ea','grid.linewidth':.6,'axes.axisbelow':True})
def mapped(case,output,title):
 w=np.load(Path(case)/'wall.npz')
 a=w['a'][:,[1,0]]*1000;b=w['b'][:,[1,0]]*1000;first=w['first'];centre=w['centre'][:,[1,0]]*1000
 points=np.split(a,first[1:]);az=w['area'][:,2];cp=w['p']/98
 fig=plt.figure(figsize=(14.6,10.3),facecolor='#f9fbfd')
 fig.text(.034,.95,'OSPREY   /   A07      •      '+title+'      /      14 m/s   ·   '+('0°' if case=='angle0' else '2°' if case in ['angle2','incidence','cambered','balance','flat'] or case.startswith('curve') else '8°')+'',fontsize=11,fontweight=700,color='#037878')
 fig.text(.034,.9,'Where pressure actually lifts the aircraft',weight='bold',fontsize=23)
 fig.text(.034,.864,'Nose at top   ·   Symmetry at centre   ·   Final saved frame   ·   White is zero on every scale. Grey marks open air.',size=12)
 # Fan triangles distribute each face force without changing its signed total.
 j=np.repeat(np.arange(len(first)),np.diff(np.r_[first,len(a)]))
 c=centre[j];d=a-c;e=b-c
 size=np.abs(d[:,0]*e[:,1]-d[:,1]*e[:,0])
 group=np.add.reduceat(size,first)
 frac=np.divide(size,group[j],out=1./np.diff(np.r_[first,len(a)])[j],where=group[j]>1e-15)
 edges=(np.arange(-560,940,2),np.arange(-940,942,2))
 density=np.zeros((len(edges[0])-1,len(edges[1])-1))
 for s,t in [(.16,.16),(.16,.68),(.68,.16)]:
    pt=c+d*s+e*t
    density+=np.histogram2d(pt[:,1],pt[:,0],bins=edges,weights=w['F'][j,1]*frac/6)[0]
 density+=density[:,::-1].copy()
 assert abs(density.sum()-w['F'][:,1].sum())<1e-7
 density=gaussian_filter(density,2.5)/.002**2
 for pos,(ttl,txt) in enumerate([('Upper surface','Pressure coefficient  ·  Cₚ'),('Lower surface','Pressure coefficient  ·  Cₚ'),('Net pressure lift','Both sides  ·  N per m² of plan area')]):
    left=.034+.322*pos
    ax=fig.add_axes([left,.472,.303,.345]);ax.set_facecolor('#e0e8ec')
    ax.set_xlim(-940,940);ax.set_ylim(938,-560);ax.set_aspect('equal');ax.set_xticks([]);ax.set_yticks([])
    ax.set_title(ttl,pad=9,size=14)
    cmap='RdBu_r' if pos<2 else 'RdBu';lim=1.25 if pos<2 else 180
    norm=Normalize(-lim,lim)
    if pos<2:
        order=np.argsort(w['centre'][:,2]*(1 if pos==0 else -1))
        order=order[(az[order]<0) if pos==0 else (az[order]>0)]
        for sign in [-1,1]:
            ax.add_collection(PolyCollection([points[k]*[sign,1] for k in order],array=cp[order],norm=norm,cmap=cmap,linewidth=0,antialiased=False))
    else:
        from matplotlib.path import Path as MPath
        from matplotlib.patches import PathPatch
        from matplotlib import image as mi
        # Rasterize a binary footprint to mask the open air.
        from PIL import Image,ImageDraw
        mask=Image.new('L',(density.shape[1],density.shape[0]),0);draw=ImageDraw.Draw(mask)
        for q in points:
            draw.polygon([tuple(p) for p in (q+[940,560])/2],fill=255)
        m=np.array(mask)>0
        ax.imshow(np.ma.masked_where(~(m|m[:,::-1]),density),origin='lower',extent=(-940,940,-560,938),norm=norm,cmap=cmap,interpolation='nearest')
    cb=fig.colorbar(plt.cm.ScalarMappable(norm,cmap),cax=fig.add_axes([left+.014,.435,.274,.014]),orientation='horizontal',ticks=[-lim,-.8*lim,-.4*lim,0,.4*lim,.8*lim,lim])
    cb.outline.set_visible(False);cb.ax.tick_params(length=2,labelsize=9)
    fig.text(left+.151,.381,txt,ha='center',fontsize=11)
    fig.text(left+.151,.352,('Blue = suction     /     Red = overpressure' if pos<2 else 'Red = downward     /     Blue = upward'),ha='center',weight='bold',size=10)
 x,y,z=w['centre'].T*1000
 f=w['F'][:,1]
 regions=[('Nose tip',x< -480),('Pod afterbody',(x>390)&(x<480)&(y<95)),('Wing beyond 520 mm',y>520),('Rear hardware',(x>=480)&(x<730)),('Full tail',x>=730),('Elevator edge¹',(x>840)&(y<290))]
 ax=fig.add_axes([.034,.102,.934,.208]);ax.set_axis_off()
 data=[]
 for desc,mask in regions:
    data.append([desc,*[f'{f[group].sum():+.3f} N' for group in (mask&(az<0),mask&(az>=0),mask)]])
 tab=ax.table(cellText=data,colLabels=['Region','Upward-facing skin','Other faces','Net pressure lift'],colWidths=[.28,.26,.21,.25],bbox=[0,0,1,1],cellLoc='right',colLoc='right')
 for (r,k),cell in tab.get_celld().items():
    cell.set_edgecolor('#f9fbfd');cell.set_facecolor(navy if r==0 else ('#ebf2f5' if r%2==1 else '#fff'))
    if k==0:cell.get_text().set_ha('left')
    if r==0:cell.get_text().set_color('white')
    if k==3 and r>0:cell.get_text().set_color('#115c93' if data[r-1][-1].startswith('+') else '#ad341e')
    if k==3 or r==0:cell.get_text().set_weight('bold')
 fig.text(.034,.062,'¹ Last 10 mm of the inner elevator, included in the tail total. Regions use geometric cuts. All loads include the mirrored half and exclude shear.',size=10)
 fig.text(.034,.038,'Maps clip extremes. Net lift is projected perpendicular to the freestream and smoothed over 5 mm for display. Table values use unsmoothed face forces.',size=10)
 fig.savefig(output,dpi=155);plt.close(fig)
if __name__=='__main__':mapped(*sys.argv[1:])
