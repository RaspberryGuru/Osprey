import numpy as np
from collections import Counter
for n in ['Round','Mid','Both']:
 a=np.fromfile(n+'.stl',offset=84,dtype=[('norm','3f'),('v','(3,3)f'),('id','u2')])['v']
 p,ids=np.unique(a.reshape(-1,3),axis=0,return_inverse=True)
 v=ids.reshape(-1,3)
 e=np.sort(np.c_[v.ravel(),np.roll(v,1,axis=1).ravel()],axis=1)
 edges,c=np.unique(e,return_counts=True,axis=0)
 y=p[edges[c==1],1]
 print(n,len(y),y.min(),y.max())
 assert y.max()<0 and c.max()==2
