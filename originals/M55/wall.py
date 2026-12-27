"""Read v1912 scalar64 label32 binary mesh. Integrate final-frame pressure independently."""
import numpy as np,re,sys
from pathlib import Path
def arr(data,dtype,count=1,start=0):
    m=re.search(rb'\n(\d+)\n\(',data[start:]);a=start+m.end();l=int(m[1])*count
    return np.frombuffer(data,dtype,l,offset=a),a+np.dtype(dtype).itemsize*l
def wall(case,step=160,alpha=8):
    base=Path(case)
    mesh=base/'constant/polyMesh'
    xyz=arr((mesh/'points').read_bytes(),'<f8',3)[0].reshape(-1,3)
    raw=(mesh/'faces').read_bytes()
    off,i=arr(raw,'<i4')
    indices,i=arr(raw,'<i4',start=i)
    owner=arr((mesh/'owner').read_bytes(),'<i4')[0]
    n,k=map(int,re.search(r'\bbody\s*\{[^}]*nFaces\s+(\d+);\s*startFace\s+(\d+);',(mesh/'boundary').read_text()).groups())
    assert n>1000
    ids=indices[off[k]:off[k+n]]
    first=off[k:k+n]-off[k]
    last=off[k+1:k+n+1]-off[k]-1
    nxt=np.arange(len(ids))+1;nxt[last]=first
    a,b=xyz[ids],xyz[ids[nxt]]
    area=.5*np.add.reduceat(np.cross(a,b),first,axis=0)
    centre=np.add.reduceat(a,first,axis=0)/(last-first+1)[:,None]
    assert np.max(abs(area.sum(0)[[0,2]]))<1e-7,area.sum(0)
    c,s=np.cos(np.deg2rad(alpha)),np.sin(np.deg2rad(alpha))
    rot=np.array([[c,0,s],[-s,0,c]])
    p=arr((base/str(step)/'p').read_bytes(),'<f8')[0][owner[k:k+n]]
    F=2*1.204*p[:,None]*(area@rot.T)
    print(case,'wall faces',n,'m²',np.linalg.norm(area,axis=1).sum()*2,'pressure D,L',F.sum(0),'area vector',area.sum(0))
    np.savez_compressed(base/'wall.npz',a=a,b=b,first=first,centre=centre,area=area,p=p,F=F)
if __name__=='__main__':
 for arg in sys.argv[1:]:wall(arg,max(int(f.name) for f in Path(arg).iterdir() if f.is_dir() and f.name.isdigit()))
