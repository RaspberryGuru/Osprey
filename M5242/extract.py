"""Developer export from M5.24.1 (run with M523 and M5241 in PYTHONPATH)."""
import json,hashlib,sys
from pathlib import Path
import numpy as np
import trial,bindings,compare,solve,transport
root,lib,out=map(Path,sys.argv[1:])
s=solve.Simple(bindings.Library(lib),root,wave=True)
s.step()
n=s.m.n
s.p[:n]=compare.read_field(root/'case/320/p')
s.boundary()
transport.gradient(s.lib,s.m,s.p,s.gp)
data=trial.pack(s)
g=s.coupled.levels[0]
grad=np.zeros((n,4),np.float32)
grad[:,:3]=s.gp.reshape(n,3)
data.update(inv=g.inv,rhs=s.b,grad=grad)
data.pop('ap')
data.pop('p')
meta=dict(n=n,faces=s.m.nf,arrays={})
h=hashlib.sha256()
with (out/'G025.bin').open('wb') as f:
    for k,a in data.items():
        print(k,a.shape,a.dtype)
        assert a.dtype in (np.int32,np.float32)
        raw=np.ascontiguousarray(a).tobytes()
        meta['arrays'][k]=[f.tell(),a.size,a.dtype.kind]
        f.write(raw)
        h.update(raw)
meta['sha256']=h.hexdigest()
(out/'G025.json').write_text(json.dumps(meta,indent=2))
