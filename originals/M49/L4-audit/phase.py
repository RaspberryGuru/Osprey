"""Compare gridded wing planforms under pure vertical translations. No fluid solve."""
from pathlib import Path
import os,sys,numpy as np,json,csv
from unittest.mock import patch
base=Path(__file__).resolve().parent
os.chdir(base.parent)
sys.path.insert(0,str(base.parent))
import mesh
from wing import transform
refs=json.loads(Path('controls.json').read_text())
def measure(name,dx,s):
    def moved(xyz,p):return transform(xyz,p)+[0,0,s*dx]
    with patch.object(mesh,'transform',moved):
        m,x0,z0=mesh.raster(refs[name]['p'],dx)
    y=(np.arange(m.shape[1])+.5)*dx
    x=x0+(np.arange(m.shape[2])+.5)*dx
    sel=(y>.503)&(y<.775)
    cols=(x>-.1)&(x<.34)
    a=m[:,sel,:][:,:,cols].sum(0)
    return (name,int(dx*1e3),s,round(np.mean((a>0).sum(1))*dx*1000,3),a.max(),round(np.mean(a.max(1)),3),round(100*(a==1).sum()/(a>0).sum(),2))
with (base/'grid-phase.csv').open('w') as f:
 w=csv.writer(f)
 w.writerow(['case','grid_mm','vertical_shift_cells','mean_occupied_chord_mm','max_thickness_cells','mean_section_peak_cells','single_cell_planform_pct'])
 for dx in [.008,.006,.005]:
    for s in [0,.25,.5,.75]:
        a=measure('A07',dx,s);b=measure('C2',dx,s)
        w.writerows([a,b])
        print(a,b,'delta',round(b[3]-a[3],2),flush=True)
