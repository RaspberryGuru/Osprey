"""Same section at 12 lattice offsets. Fraction of chord open along vertical links."""
from vrun import *
import csv
rows=[]
for y in [545,600,740,808,871]:
    for source in (['stl','design'] if y<774 else ['stl']):
        seg=section(y) if source=='stl' else native(y)
        width=np.ptp(seg[:,:,0]);depth=np.ptp(seg[:,:,1])
        for dx in [6,3,1.5,.75,.375,.1875,.1]:
            result=[]
            for off in np.arange(12)/12:
                so,lo,out=layout(seg,dx,off)
                cx,cz,x,z,r,u,v=out[1]
                bypass=np.unique(x[(u==0)&(v==0)])
                result.append(100*len(bypass)/len(np.unique(x)))
            rows.append([y,source,dx,width,depth,width/dx,depth/dx,np.min(result),np.mean(result),np.max(result)])
with open('sampling.csv','w') as f:
 w=csv.writer(f);w.writerow('station_mm source dx_mm width_mm depth_mm cells_chord cells_depth min_open_pct mean_open_pct max_open_pct'.split());w.writerows(rows)
