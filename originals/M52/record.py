from cases import *
from pathlib import Path
import csv,io,zipfile,os

class Resume:
 def __init__(self,folder,key):
    self.folder=folder;folder.mkdir(parents=True,exist_ok=True)
    self.key=key
 def slots(self):
    slots=[]
    for j in (0,1):
        p=self.folder/f'state-{j}.json'
        if not p.exists():continue
        try:m=load(p)
        except (OSError,ValueError):continue
        if m.get('key')!=self.key:raise ValueError('Different grid or code. Refusing to mix checkpoints.')
        slots.append((m['k'],j,m))
    return sorted(slots,reverse=True)
 def save(self,s,k,h,seconds):
    prev=self.slots()
    j=1-prev[0][1] if prev else 0
    path=self.folder/f'state-{j}.bin'
    tmp=path.with_suffix('.partial')
    hashcode=hashlib.sha256()
    with tmp.open('wb') as f:
        def push(a):
            b=np.ascontiguousarray(a,np.float64)
            if not np.isfinite(b).all():raise FloatingPointError('Nonfinite snapshot')
            f.write(memoryview(b));hashcode.update(b)
        push(h[:k*s.batch])
        for g,ids in s.blocks():push(host(g.a[:,ids]))
        f.flush();os.fsync(f.fileno());size=f.tell()
    os.replace(tmp,path)
    store(path.with_suffix('.json'),dict(k=k,key=self.key,sha=hashcode.hexdigest(),size=size,seconds=seconds))
    print('Saved coupled fields at coarse step',k,flush=True)
 def restore(self,s,h):
    states=self.slots()
    for k,j,m in states:
        path=self.folder/f'state-{j}.bin'
        sha=hashlib.sha256()
        try:
            if path.stat().st_size!=m['size'] or not 0<k*s.batch<len(h):raise IOError('Invalid size or step')
            with path.open('rb') as f:
                def grab(rows,cols):
                    b=f.read(rows*cols*8);sha.update(b)
                    if len(b)!=rows*cols*8:raise IOError('Short read')
                    return np.frombuffer(b,dtype=np.float64).reshape(rows,cols)
                h[:k*s.batch]=grab(k*s.batch,3)
                for g,ids in s.blocks():g.a[:,ids]=s.xp.asarray(grab(19,len(ids)))
                if sha.hexdigest()!=m['sha'] or f.read(1):raise IOError('Checksum mismatch')
            print('Restored coupled state at coarse step',k,flush=True)
            return k,m['seconds']
        except OSError as e:print('Ignoring damaged state',j,e)
    if states:raise IOError('No intact checkpoint. Inspect saved files before restarting.')
    return 0,0.
 def retire(self):
    for j in (0,1):
        for ext in ('json','bin','partial'):(self.folder/f'state-{j}.{ext}').unlink(missing_ok=True)

def metrics(name,h):
    factor,mm,design=JOBS[name]
    n=len(h)
    if n!=(44000 if mm==6 else 88000) or h.shape!=(n,3) or not np.isfinite(h).all():raise ValueError('Invalid sample series')
    ref=np.array([REF[design][key] for key in ('D','L','Cm')])
    a,b=np.split(h[n*3//5:],2);tail=h[n*3//5:]
    mean=tail.mean(0);drift=abs(a.mean(0)-b.mean(0))
    odd=tail[::2];even=tail[1::2]
    gap=np.sqrt(np.mean((odd-even)**2,axis=0))
    lim=np.array([.05*mean[0],.05*mean[1],.02])
    tolerance=ref.copy();tolerance[:2]*=[.25,.20];tolerance[2]=.06
    tests=dict(window=drift<lim,reference=abs(mean-ref)<tolerance,
               parity=abs(odd.mean(0)-even.mean(0))<2*lim,
               alternating=gap<np.array([.20*mean[0],.20*mean[1],.05]))
    blocks=tail.reshape(8,-1,3).mean(1)
    return dict(case=name,steps=n,dt_us=1e6/n,columns=['D_N','L_N','Cm'],mean=mean.tolist(),ref=ref.tolist(),
                drift=drift.tolist(),odd=odd.mean(0).tolist(),even=even.mean(0).tolist(),rms_gap=gap.tolist(),
                blocks=blocks.tolist(),checks={k:v.tolist() for k,v in tests.items()},
                passed=all(bool(v.all()) for v in tests.values()))

def decision(rows):
    notes=[];deltas={}
    for name in FIRST:
        if name not in rows:notes.append(name+' missing')
    for name,r in rows.items():
        for k,vals in r['checks'].items():
            if not all(vals):notes.append(name+' '+k+': '+', '.join(v for v,ok in zip(r['columns'],vals) if not ok))
    for name,rel,cm in [('air3',.03,.01),('fine',.10,.02)]:
        if 'air2' in rows and name in rows:
            a=np.array(rows['air2']['mean']);d=np.array(rows[name]['mean'])-a
            deltas[name+'_minus_air2']=d.tolist()
            if not np.all(abs(d)<np.array([.02*abs(rows[name]['mean'][0]),rel*abs(a[1]),cm])):
                notes.append(('domain' if name=='air3' else 'local grid')+' sensitivity')
    controls_ok=not notes
    if 'control' not in rows:notes.append('C2 comparison pending')
    threshold=None
    if all(k in rows for k in JOBS):
        # Empirical drag ranking guard, not a statistical confidence interval.
        spread=max(np.ptp(np.asarray(r['blocks'])[:,0]) for r in rows.values())
        threshold=max(spread,*(abs(q[0]) for q in deltas.values()))
        delta=np.array(rows['control']['mean'])-rows['fine']['mean']
        ref=np.array(rows['control']['ref'])-rows['fine']['ref']
        deltas['C2_minus_A07']=delta.tolist()
        if abs(delta[0]-ref[0])>max(.10,threshold):notes.append('C2 drag response disagrees')
        if abs(delta[1]-ref[1])>.75:notes.append('C2 lift response disagrees')
        if threshold>=.02*rows['fine']['mean'][0]:notes.append('drag spread reaches 2%')
    return dict(design_convergence_count=0,requires_equal_lift_and_trim=True,status='HOLD' if notes else 'CONDITIONAL • coarse screening only',reasons=notes,
                ready_for_control=controls_ok,delta=deltas,drag_resolution_guard_N=threshold)

def read_case(p):
    with np.load(p,allow_pickle=False) as f:
        info=json.loads(str(f['info']));h=f['h']
    if hashlib.sha256(h.tobytes()).hexdigest()!=info['sha']:raise IOError('Result history checksum mismatch')
    return h,dict(**info,**metrics(p.stem,h))
def finish(folder,name,h,info):
    dest=folder/(name+'.npz');tmp=dest.with_suffix('.partial')
    info['sha']=hashlib.sha256(h.tobytes()).hexdigest()
    with tmp.open('wb') as f:np.savez(f,h=h,info=json.dumps(info))
    os.replace(tmp,dest)
    return read_case(dest)[1]
def review(folder,book,publish=False):
    rows={}
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED,compresslevel=2) as z:
        for name in JOBS:
            p=folder/(name+'.npz')
            if not p.exists():continue
            h,r=read_case(p);rows[name]=r
            if publish:
                b=io.StringIO()
                np.savetxt(b,np.column_stack([np.arange(1,len(h)+1)/len(h),h]),delimiter=',',header='time_s,D_N,L_N,Cm',comments='',fmt='%.17g')
                z.writestr(name+'.csv',b.getvalue())
        report=dict(decision=decision(rows),cases=rows,ledger=book,notes='Unpowered 14 m/s. Mean over the last 0.4 s. Do not rank below the empirical drag guard.')
        z.writestr('report.json',json.dumps(report,indent=2,allow_nan=False))
    if publish:
        temp=folder/'report.tmp';temp.write_bytes(buf.getvalue())
        dest=folder/'Osprey-open-air-results.zip';os.replace(temp,dest)
        if dest.read_bytes()!=buf.getvalue():raise IOError('Bundle readback failed')
        store(folder/'report.json',report)
        print('Results',dest,flush=True)
    return report
