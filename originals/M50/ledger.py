"""Conservative wall-time estimates. Colab remains authoritative for actual charges."""
from pathlib import Path
import hashlib,json,math,time,os,uuid
import numpy as np

CAPS={'calibration':15.,'resolution':20.,'search':45.,'validation':15.}
RESERVE=5.
class Pause(Exception): pass

def store(path,data):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    buf=json.dumps(data,sort_keys=True,indent=1,allow_nan=False).encode()
    temp=path.with_name(path.name+'.partial')
    with temp.open('wb') as h:
        h.write(buf);h.flush();os.fsync(h.fileno())
    os.replace(temp,path)
    if path.read_bytes()!=buf: raise IOError('Write verification failed for '+str(path))

def load(path):
    return json.loads(Path(path).read_text())

class Meter:
    def __init__(self,root,stage,rate,start,extra=0.,clock=time.monotonic,setup=180.,limit=5.):
        if stage not in CAPS or not math.isfinite(rate) or rate<=0:raise ValueError('Enter a positive CU/h rate from Colab.')
        if not math.isfinite(extra) or extra<0 or not math.isfinite(setup) or setup<0:raise ValueError('Invalid used CU or setup allowance.')
        self.path=Path(root)/'budget.json'
        self.stage=stage;self.rate=rate;self.effective=rate*1.20;self.clock=clock
        self.id=uuid.uuid4().hex
        if self.path.exists():
            book=load(self.path)
            if book['schema']!=1 or set(book['spent'])!=set(CAPS):raise ValueError('Unrecognised budget')
        else:
            if any(Path(root).glob('*/**/done.json')) or (Path(root)/'experiment.json').exists():
                raise ValueError('Missing budget ledger. Reconcile with Colab before continuing.')
            book={'schema':1,'spent':dict.fromkeys(CAPS,0.),'sessions':[],'adjustment':0.}
        self.book=book
        if any(not math.isfinite(x) or x<0 for x in [*book['spent'].values(),book['adjustment']]):
            raise ValueError('Invalid ledger')
        # extra is a floor on all prior sessions, never a credit or reset.
        prior=sum(book['spent'].values())+book['adjustment']
        book['adjustment']+=max(0.,extra-prior)
        self.closed=False;self.before=book['spent'][stage]
        total=sum(book['spent'].values())+book['adjustment']
        self.available=max(0.,min(CAPS[stage]-self.before,100.-RESERVE-total,limit))
        self.start=start-setup
        self.stop=self.start+3600*self.available/self.effective
        self.reserved=0.;self.deadline=0
        self.session=dict(id=self.id,stage=stage,CU_hour=rate,padded_rate=self.effective,
            utc=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),setup_allowance_s=setup)
        book['sessions'].append(self.session)
        self.commit(120)
    def remaining(self):return self.stop-self.clock()
    def used(self):return max(0.,self.clock()-self.start)*self.effective/3600
    def commit(self,advance=120,terminal=False):
        if self.closed:return
        if self.path.exists() and self.reserved:
            if load(self.path)['sessions'][-1]['id']!=self.id:raise Pause('Another notebook session took ownership. Use one runtime.')
        charge=self.used()+advance*self.effective/3600
        if not terminal:charge=max(self.reserved,min(self.available,charge),self.used())
        self.reserved=charge
        self.session.update(charged_estimate=charge,finalized=terminal)
        self.book['spent'][self.stage]=self.before+charge
        store(self.path,self.book)
        self.deadline=self.clock()+max(0.,advance-60.)
        self.closed=terminal
    def guard(self,lead=150):
        if self.closed or self.remaining()<=lead:raise Pause('Budget cutoff. Remaining time is reserved for checkpoint and release.')
        if self.clock()>=self.deadline:self.commit()
    def report(self):
        prior=sum(self.book['spent'].values())+self.book['adjustment']-self.reserved
        return (f'{self.stage} {self.before+self.used():.2f}/{CAPS[self.stage]:g} CU | '
                f'total estimate {prior+self.used():.2f}/100 CU | '
                f'{max(0,self.remaining())/60:.1f} min to cutoff')
    def finish(self):
        # Include an allowance for termination after a normal return.
        self.commit(30,True)

class Fields:
    """Rotating snapshots. A manifest is published only after a complete field."""
    def __init__(self,path,key,shape):
        self.path=Path(path);self.path.mkdir(parents=True,exist_ok=True)
        self.key=key;self.shape=tuple(shape)
    def slots(self):
        found=[]
        for i in (0,1):
            f=self.path/f'slot{i}.json'
            if not f.exists():continue
            try:m=load(f)
            except (ValueError,OSError):continue
            if m.get('key')!=self.key:raise ValueError('Snapshot belongs to another mesh or solver.')
            if tuple(m['shape'])!=self.shape:raise ValueError('Snapshot dimensions changed.')
            found.append((m['step'],i,m))
        return sorted(found,reverse=True)
    def save(self,a,step,history,seconds,copy=lambda x:x):
        assert a.shape==self.shape and a.dtype in (np.float32,np.float64)
        candidates=self.slots()
        slot=1-candidates[0][1] if candidates else 0
        target=self.path/f'slot{slot}.bin';tmp=target.with_suffix('.partial')
        digest=hashlib.sha256();flat=a.reshape(-1)
        with tmp.open('wb') as h:
            for j in range(0,flat.size,8388608):
                piece=np.ascontiguousarray(copy(flat[j:j+8388608]))
                if not np.isfinite(piece).all():raise FloatingPointError('Nonfinite field')
                digest.update(piece);h.write(memoryview(piece))
            h.flush();os.fsync(h.fileno())
        os.replace(tmp,target)
        store(target.with_suffix('.json'),dict(key=self.key,shape=self.shape,step=step,history=history,
            seconds=seconds,sha256=digest.hexdigest(),history_sha=hashlib.sha256(np.asarray(history,np.float64).tobytes()).hexdigest()))
    def restore(self,a,put=None):
        assert a.shape==self.shape and a.dtype in (np.float32,np.float64)
        for step,i,m in self.slots():
            path=self.path/f'slot{i}.bin'
            try:
                if hashlib.sha256(np.asarray(m['history'],np.float64).tobytes()).hexdigest()!=m['history_sha']:raise IOError('History checksum mismatch')
                if path.stat().st_size!=a.nbytes:raise IOError('Incomplete')
                digest=hashlib.sha256();flat=a.reshape(-1)
                with path.open('rb') as h:
                    for j in range(0,flat.size,8388608):
                        piece=h.read(min(8388608,flat.size-j)*a.itemsize)
                        digest.update(piece);v=np.frombuffer(piece,a.dtype)
                        if put:put(flat[j:j+len(v)],v)
                        else:flat[j:j+len(v)]=v
                if digest.hexdigest()!=m['sha256']:raise IOError('Checksum mismatch')
                return m
            except OSError as err:
                print('Ignoring unreadable checkpoint',path,err)
        return None
    def retire(self):
        for i in (0,1):
            for ext in ('json','bin','partial'):
                (self.path/f'slot{i}.{ext}').unlink(missing_ok=True)
