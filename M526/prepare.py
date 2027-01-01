"""Developer fixture builder. Supply M523 on PYTHONPATH, a matching library, G025 job and first-step OpenFOAM replay directories."""
import sys, json, hashlib, gzip, re
from pathlib import Path
import numpy as np
import solve,bindings,compare

lib,job,refdir=map(Path,sys.argv[1:])
data=bytearray()
meta=dict(cap=128,tolerance=1e-4,arrays={},levels=[],cases=[],relaxation=.3)
def put(key,x):
    raw=np.ascontiguousarray(x,dtype='<i4' if x.dtype.kind in 'iu' else '<f4')
    assert np.isfinite(raw).all()
    meta['arrays'][key]=[len(data),raw.size,raw.dtype.kind]
    data.extend(raw.tobytes())
def relative(v,b):
    return float(np.linalg.norm(v.astype(float)-b)/np.linalg.norm(b))
for key in ['foam','off']:
    s=solve.Simple(bindings.Library(lib),job,wave=True)
    if key=='off':s.src.fill(0)
    first=s.step()
    p=s.coupled
    if key=='foam':
        for i,l in enumerate(p.levels):
            print('level',i,l.n,len(l.col))
            meta['levels'].append(l.n)
            for field in ('off','col','w','g','inv','group'):
                if field=='group' and i==len(p.levels)-1:continue
                put(str(i)+field,getattr(l,field))
        put('factor',p.factor)
        m=p.levels[-1].n
        inverse=np.empty((m,m),np.float32)
        for j,row in enumerate(inverse):
            s.lib.call('pr_direct',p.factor,np.eye(m,dtype=np.float32)[j],row)
        put('inverse',(inverse+inverse.T)*.5)
        fine=p.levels[0]
        keep=[l.w.copy() for l in p.levels]
        ground=fine.g.copy()
    else:
        assert np.array_equal(ground,p.levels[0].g) and all(np.array_equal(l.w,w) for l,w in zip(p.levels,keep))
    b=s.b
    foam=compare.read_field(refdir/key/'1/p')/.3
    log=(refdir/('ref.log' if key=='foam' else 'off.log')).read_text()
    v=re.search('Solving for p, Initial residual = 1, Final residual = ([0-9.e+-]+), No Iterations ([0-9]+)',log)
    if key=='foam':assert v[0] in (job/'solve.log').read_text()
    l=p.levels[0]
    flux=l.w.astype(float)*(foam[l.owner]-foam[l.col])
    ax=l.g*foam + np.bincount(l.owner,flux,l.n)-np.bincount(l.col,flux,l.n)
    meta['cases'].append(dict(name=key,foamL1=float(v[1]),foamCycles=int(v[2]),foamOnBloodL2=relative(ax,b),bloodL1=first['pressure']['final'],bloodCycles=first['pressure']['cycles'],originalFieldDelta=relative(s.p[:l.n]/.3,foam)))
    print(meta['cases'][-1])
    put(key+'B',b);put(key+'P',foam)
    del s,p
meta['sha256']=hashlib.sha256(data).hexdigest()
Path('data/levels.json').write_text(json.dumps(meta,indent=2)+'\n')
for k in range(0,len(data),32000000):
    Path('data/pressure.%02d.gz'%(k//32000000)).write_bytes(gzip.compress(data[k:k+32000000],compresslevel=5,mtime=0))
