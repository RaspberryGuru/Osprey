from pathlib import Path
import numpy as np,re,sys
from scipy.spatial import cKDTree
d=Path(sys.argv[1])
def centers(folder):
 p=np.load(folder/'grid.npy')
 return ((p[1:,1:]+p[1:,:-1]+p[:-1,1:]+p[:-1,:-1])/4).reshape(-1,2)
pts=centers(d)
idx=cKDTree(centers(Path('C0'))).query(pts)[1]
for field in ['U','p','k','omega']:
 f=Path('C0/600')/field
 buf=f.read_bytes();m=re.search(rb'\n(\d+)\n\(',buf)
 n=int(m[1]);v=3 if field=='U' else 1
 a=np.frombuffer(buf,dtype='<f8',count=n*v,offset=m.end()).reshape(n,v)[idx]
 path=d/'0'/field
 typ='vector' if v==3 else 'scalar'
 val='\n'.join(('(%.10g %.10g %.10g)'%tuple(i) if v==3 else '%.10g'%i[0]) for i in a)
 path.write_text(re.sub('internalField uniform [^;]+;',f'internalField nonuniform List<{typ}>\n{len(a)}\n(\n'+val+'\n);',path.read_text()))
