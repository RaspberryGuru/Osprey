"""Read-after-write verified files, restart journals and one campaign writer."""
import json, hashlib, gzip, threading, uuid, time, os
from pathlib import Path
def canonical(x):
    def convert(v):
        if isinstance(v,Path):return str(v)
        if hasattr(v,'tolist'):return v.tolist()
        raise TypeError(type(v).__name__)
    return json.dumps(x,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':'),default=convert).encode('utf8')
def sha(b):return hashlib.sha256(b).hexdigest()
def key(x):return sha(canonical(x))
def atomic(path,b):
    path=Path(path); path.parent.mkdir(exist_ok=True,parents=True)
    part=path.with_name('.'+path.name+'.partial')
    if isinstance(b,str):b=b.encode('utf8')
    with part.open('wb') as f:
        f.write(b)
        f.flush()
        try:os.fsync(f.fileno())
        except OSError as exc:
            if exc.errno not in (22,95):raise
    os.replace(part,path)
    if sha(path.read_bytes())!=sha(b):raise IOError(f'Readback mismatch at {path}')
def put(path,payload):
    raw=canonical({'sha256':key(payload),'payload':payload})
    atomic(path,gzip.compress(raw,compresslevel=3,mtime=0) if path.suffix=='.gz' else raw)
def read(path):
    b=path.read_bytes()
    if path.suffix=='.gz':b=gzip.decompress(b)
    v=json.loads(b)
    if key(v['payload'])!=v['sha256']: raise IOError(f'Damaged checkpoint at {path}. Stop and preserve this folder.')
    return v['payload']
def bind(path,value):
    if path.exists():
        if key(read(path))!=key(value):raise RuntimeError(f'Campaign mismatch at {path}. Restore original settings or use a different campaign ID.')
    else:put(path,value)
def history(root,signature):
    found=[]; previous=signature
    for f in sorted(root.glob('gen-*/checkpoint.json'),key=lambda p:int(p.parent.name[4:])):
        c=read(f)
        if c['previous']!=previous or c['generation']!=len(found)+1 or c['generation']!=int(f.parent.name[4:]):
            raise RuntimeError(f'Non-contiguous checkpoint chain at {f}. Check campaign storage and campaign ID.')
        previous=key(c);found.append(c)
    return found
class Writer:
    """Expiry protects against an abandoned writer, never ends a running campaign."""
    def __init__(self,root):
        self.path=root/'writer.json';self.token=uuid.uuid4().hex
        self.stop=threading.Event();self.error=None
    def data(self):return canonical(dict(writer=self.token,heartbeat=time.time()))
    def mine(self):return json.loads(self.path.read_bytes())['writer']==self.token
    def check(self):
        if self.error:raise RuntimeError('Lost the campaign writer lease') from self.error
    def beat(self):
        while not self.stop.wait(35):
            try:
                if not self.mine():raise RuntimeError('Another writer detected')
                atomic(self.path,self.data())
            except Exception as exc:
                self.error=exc
                return
    def __enter__(self):
        self.path.parent.mkdir(exist_ok=True,parents=True)
        if self.path.exists():
            if time.time()-json.loads(self.path.read_bytes())['heartbeat']<180:
                raise RuntimeError('Local campaign already active. Use one runtime. After a crash allow up to 3 minutes for writer expiry.')
            self.path.rename(self.path.with_name('expired-'+self.token+'.json'))
        with self.path.open('xb') as f:f.write(self.data())
        if not self.mine():raise RuntimeError('Cannot verify the Drive lease')
        self.thread=threading.Thread(target=self.beat,daemon=True)
        self.thread.start()
        return self
    def __exit__(self,*args):
        self.stop.set();self.thread.join()
        if self.path.exists() and self.mine():self.path.unlink()
