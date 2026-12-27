import numpy as np, time
from pathlib import Path
print(time.strftime('%H:%M:%S'))
for k in ['','T','F','S']:
 for n in ['B','C1','C2','C3']:
  d=Path(n+k)
  files=list(d.glob('postProcessing/loads/0/coefficient.dat'))
  if not files:continue
  a=np.loadtxt(files[0],ndmin=2)
  if a.shape[0]<1:continue
  d,l,m=a[-20:,[1,3,5]].mean(0)*[47.78676,47.78676,1.]
  print(n+k,'t',a[-1,0], 'D %.4f L %.4f Cm %.5f adj %.4f'%(d,l,m,d+.21*(37.33-l)))
