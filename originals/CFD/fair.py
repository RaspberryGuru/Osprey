import numpy as np,struct
from pathlib import Path
src=Path('BV.stl').read_bytes()
a=np.frombuffer(src[84:],dtype=[('n','<3f'),('p','<f4',(3,3)),('id','<u2')]).copy()
x,y,z=a['p'].transpose(2,0,1)
ix=(x>.317)&(x<.387)&(y<.108)&(z<-.026)
x[ix]=.317+(x[ix]-.317)*2.5
p,q,r=a['p'].transpose(1,0,2)
u=np.cross(q-p,r-p)
a['n']=u/np.maximum(np.linalg.norm(u,axis=1)[:,None],1e-16)
print('tail end',x[ix].max(), 'zmax',z[ix].max())
Path('FV.stl').write_bytes(src[:84]+a.tobytes())
