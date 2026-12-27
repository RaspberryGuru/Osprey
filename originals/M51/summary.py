import numpy as np,csv
from pathlib import Path
def metrics(h):
    ht=h[(h[:,0]>4)&(h[:,0]<=8)]
    a=ht[ht[:,0]<=6,1:].mean(0);b=ht[ht[:,0]>6,1:].mean(0)
    paired=h[:len(h)//2*2].reshape(-1,2,3)
    paired=paired[(paired[:,0,0]>4)&(paired[:,1,0]<=8)]
    rms=np.sqrt(np.mean((paired[:,0,1:]-paired[:,1,1:])**2,0))
    return [*ht[:,1:].mean(0),*a,*b,*rms]
with open('section-results.csv','w') as f:
 w=csv.writer(f);w.writerow('method,offset_cells,CD,CL,CD_4to6,CL_4to6,CD_6to8,CL_6to8,CD_pair_rms,CL_pair_rms'.split(','))
 for method in [0,1]:
  for phase in [0.,.5]:
   h=np.loadtxt(next(Path('.').glob(f'n38_s{phase}_b{method}_a8.0*.csv')),delimiter=',',skiprows=1)
   assert h[-1,0]>=8 and np.isfinite(h).all()
   out=metrics(h);print(method,phase,np.round(out,5));w.writerow([['halfway','interpolated'][method],phase,*out])
