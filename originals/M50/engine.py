"""Matched, one-second A07 diagnostics. The raw CUDA kernel is unchanged for FP32."""
import math, os, sys, time, io, re, csv, hashlib, json, zipfile, threading, traceback
from pathlib import Path
import numpy as np
from ledger import Meter, Fields, store, load, Pause

N0=31819
CASES={'baseline':(8,N0,'float32'),'half_dt':(8,2*N0,'float32'),
       'double':(8,2*N0,'float64'),'grid6':(6,2*N0,'float32')}
MODES={'paired':('baseline','half_dt'),'baseline':('baseline',),
       'precision':('double',),'mesh':('grid6',)}
REF=np.array([9.655152368417145,38.175939112843665,.0027317286815])
NAMES=('D_N','L_N','Cm')
ROOT=Path(__file__).resolve().parent
OLD='bd98bc8f9f1fa70505a85431cc19e7c07462dc3b76019ca9e1d73a2da60d9ece'
def geometry(mm):
    with np.load(ROOT/f'a07_{mm}.npz') as d:
        shape=tuple(map(int,d['shape']))
        mask=np.unpackbits(d['solid'],count=int(np.prod(shape))).reshape(shape)
        assert int(mask.sum())=={8:28425,6:66852}[mm]
        return mask,float(d['x']),float(d['z'])

def kernel(dtype):
    s=(ROOT/'lbm.cu').read_text()
    if dtype=='float64':
        s=s.replace('float','double').replace('sqrtf','sqrt')
        s=re.sub(r'(?<=[.0-9])f\b','',s)
    return s

def parameters(name,angle=8.,velocity=14.):
    mm,n,dtype=CASES[name]
    dx=mm/1000
    a=math.radians(angle);c=math.cos(a);s=math.sin(a)
    u=velocity/(dx*n)
    tau=.5+3*1.51e-5/(dx*dx*n)
    # Physical force scale for the full aircraft with a symmetric half domain.
    scale=2*1.204*(n*dx)**2*dx**2
    # Add 52 mm * Fx to translate the pitch reference from z=0 to -52 mm.
    M=scale*np.array([[c,s,0],[-s,c,0],[.052/(47.78676*.226815),0,1/(47.78676*.226815)]])
    return (u*c,u*s,tau,dx),M

class GPU:
    def __init__(self,cp,n):
        self.cp=cp
        self.dtype=CASES[n][2]
        self.op=cp.RawKernel(kernel(self.dtype),'advance',options=('--std=c++14',))
        self.op.compile()
    def allocate(self,g,name,angle=8.,velocity=14.):
        m,x,z=g
        cp=self.cp
        typ=np.dtype(self.dtype).type
        cp.get_default_memory_pool().free_all_blocks()
        need=m.size*(38*np.dtype(typ).itemsize+1)+10**9
        free,_=cp.cuda.runtime.memGetInfo()
        if free<need:raise MemoryError(f'Need {need/1e9:.2f} GB free. CUDA reports {free/1e9:.2f} GB.')
        args,self.scale=parameters(name,angle,velocity)
        self.fixed=(cp.asarray(m),*map(np.int32,m.shape[::-1]),*map(typ,(*args,x,z)))
        self.a=cp.empty((19,m.size),dtype=typ);self.b=cp.empty_like(self.a)
        self.grid=((m.size+255)//256,)
        self.bad=cp.zeros(1,cp.int32)
        self.buf=cp.zeros((64,3),cp.float64)
    def launch(self,slot,init=False):
        self.op(self.grid,(256,),(self.a,self.b,*self.fixed,self.buf[slot],np.int32(not init),np.int32(init),self.bad))
        self.a,self.b=self.b,self.a
    def advance(self,n):
        # A different FP64 accumulator per timestep. One transfer per batch.
        assert 1<=n<=len(self.buf)
        self.buf.fill(0)
        for i in range(n):self.launch(i)
        vals=self.buf[:n].get()@self.scale.T
        if self.bad.item() or not np.isfinite(vals).all():raise FloatingPointError('Flow outside stability bounds.')
        return vals
    def put(self,a,v):a.set(np.array(v,copy=True))
    def copy(self,a):return a.get()
    def release(self):
        self.a=self.b=self.buf=self.bad=self.fixed=None
        self.cp.get_default_memory_pool().free_all_blocks()
    def smoke(self,name):
        m=np.zeros((24,14,40),np.uint8)
        g=(m,-.1,-.096)
        self.allocate(g,name);self.launch(0,True)
        a=self.a.copy()
        if self.advance(17).any() or float(self.cp.max(self.cp.abs(a-self.a)))>3e-6:
            raise ValueError('Free-stream check failed')
        del a
        self.release()
        m[10:14,:5,15:19]=1
        self.allocate(g,name,0);self.launch(0,True)
        v=self.advance(3)
        if not (v[0,0]>0 and abs(v[0,1])<1e-4 and v[0,0]!=v[1,0]):
            raise ValueError('Force sign or per-step accumulation failed')
        self.release()

def analyse(name,h):
    mm,n,dtype=CASES[name]
    h=np.asarray(h,dtype=np.float64)
    if h.shape!=(n,3) or not np.isfinite(h).all():raise ValueError('History incomplete')
    step=np.arange(1,n+1)
    tail=5*step>3*n
    prev=tail & (5*step<=4*n)
    last=5*step>4*n
    mean=h[tail].mean(0)
    w1=h[prev].mean(0);w2=h[last].mean(0)
    drift=abs(w1-w2)
    limit=np.array([.05*mean[0],.05*mean[1],.02])
    ref_limit=np.array([.25*REF[0],.20*REF[1],.06])
    legacy=h[tail & ((step%16==0)|(step==n))].mean(0)
    odd=h[tail & (step%2==1)].mean(0);even=h[tail & (step%2==0)].mean(0)
    # Weighted blocks handle a partial last block and both integration boundaries.
    bins=(step[tail]-1)//16
    starts=np.r_[0,np.flatnonzero(np.diff(bins))+1]
    counts=np.diff(np.r_[starts,tail.sum()])
    blocks=np.add.reduceat(h[tail],starts,axis=0)/counts[:,None]
    np.testing.assert_allclose(np.average(blocks,weights=counts,axis=0),mean,rtol=1e-9,atol=1e-10)
    checks={'drift':(drift<limit).tolist(),'reference':(abs(mean-REF)<=ref_limit).tolist(),
            'sampling':(abs(mean-legacy)<limit).tolist()}
    return dict(case=name,steps=n,dx_mm=mm,dt_us=1e6/n,field=dtype,columns=NAMES,
        mean=mean.tolist(),reference=REF.tolist(),window1=w1.tolist(),window2=w2.tolist(),
        drift=drift.tolist(),limit=limit.tolist(),odd=odd.tolist(),even=even.tolist(),
        stride16=legacy.tolist(),stride16_minus_all=(legacy-mean).tolist(),
        std=h[tail].std(axis=0).tolist(),checks=checks,
        passed=all(all(v) for v in checks.values()))

def describe(r):
    print(f"\n{r['case']}  •  {r['steps']:,} steps  •  {r['dt_us']:.4f} µs  •  {r['field']}")
    print('             All steps   Every 16th      Odd       Even     Drift     Limit   OpenFOAM')
    for i,key in enumerate(NAMES):
        print(f'{key:10s}'+''.join(f"{r[k][i]:11.5f}" for k in ('mean','stride16','odd','even','drift','limit','reference')))
    for test,v in r['checks'].items():
        failed=', '.join(k for k,ok in zip(NAMES,v) if not ok)
        print(test,('failed for '+failed) if failed else 'passed')
    print(flush=True)

def compare(rows):
    out={}
    for first,second in [('baseline','half_dt'),('half_dt','double'),('half_dt','grid6')]:
        if first not in rows or second not in rows:continue
        a=np.array(rows[first]['mean']);b=np.array(rows[second]['mean'])
        limits=np.r_[.10*abs(a[:2]),.02]
        ok=bool(np.all(abs(b-a)<limits) and rows[first]['passed'] and rows[second]['passed'])
        out[second]=dict(first=first,second=second,delta=(b-a).tolist(),limits=limits.tolist(),consistent=ok)
    return out

def identify(name):
    h=hashlib.sha256()
    for file in ('engine.py','ledger.py','lbm.cu',f'a07_{CASES[name][0]}.npz'):
        h.update((ROOT/file).read_bytes())
    h.update(str((name,CASES[name])).encode())
    return h.hexdigest()

def read_result(path,name):
    obj=load(path)
    if obj['key']!=identify(name) or obj['case']!=name:raise ValueError('Incompatible saved result')
    h=np.asarray(obj['history'],float)
    if hashlib.sha256(h.tobytes()).hexdigest()!=obj['digest']:raise IOError('Result integrity failed')
    return h,analyse(name,h)

def run_case(folder,name,meter,gpu,checkpoint=300):
    folder.mkdir(exist_ok=True,parents=True)
    dest=folder/'result.json'
    if dest.exists():
        print('Already complete',name)
        return read_result(dest,name)[1]
    mm,n,dtype=CASES[name]
    t0=time.monotonic();prior=0.
    print(f'{name} • {mm} mm • {n:,} steps • {1e6/n:.4f} µs • {dtype}',flush=True)
    meter.guard()
    gpu.smoke(name)
    gpu.allocate(geometry(mm),name)
    key=identify(name)
    snaps=Fields(folder,key,gpu.a.shape)
    h=np.empty((n,3),dtype=np.float64)
    k=0
    try:
        r=snaps.restore(gpu.a,gpu.put)
        if r:
            k=r['step'];prior=r['seconds']
            if not 0<k<n or np.shape(r['history'])!=(k,3):raise ValueError('Invalid progress')
            h[:k]=r['history']
            print('Resuming after step',k)
        else:gpu.launch(0,True)
        initial=k;start=last=time.monotonic();update=0
        def save():
            meter.commit(180)
            snaps.save(gpu.a,k,h[:k].tolist(),prior+time.monotonic()-t0,gpu.copy)
            print('Checkpoint written at step',k,flush=True)
        while k<n:
            try:meter.guard()
            except Pause:
                if k>initial and meter.remaining()>60:save()
                raise
            count=min(64,n-k)
            h[k:k+count]=gpu.advance(count)
            if k==0 and name=='baseline':
                anchors=np.array([[-469.43725825,-120.68180377,1.61170289],[-333.56431336,-169.03387601,2.86555648]])
                np.testing.assert_allclose(h[[15,31]],anchors,rtol=.0002,atol=.002,err_msg='A07 startup disagrees with previous L4')
                print('Both A07 startup anchors matched.',flush=True)
            k+=count
            now=time.monotonic()
            if now-update>30 or k==n:
                eta=(now-start)*(n-k)/(k-initial)
                print(f'{name} {k/n:6.1%} | ETA {eta/60:.1f} min | '+meter.report(),flush=True)
                update=now
            if now-last>=checkpoint and k<n and meter.remaining()>210:
                save();last=time.monotonic()
        metrics=analyse(name,h)
        store(dest,dict(case=name,key=key,history=h.tolist(),elapsed_s=prior+time.monotonic()-t0,
                        digest=hashlib.sha256(h.tobytes()).hexdigest()))
        read_result(dest,name)
        snaps.retire()
        return metrics
    finally:gpu.release()

def export(folder,ledger):
    rows={};data=io.BytesIO()
    with zipfile.ZipFile(data,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=4) as z:
        for name in CASES:
            p=folder/name/'result.json'
            if not p.exists():continue
            h,r=read_result(p,name)
            r['elapsed_s']=load(p)['elapsed_s']
            rows[name]=r
            t=np.arange(1,len(h)+1)/len(h)
            csvbuf=io.StringIO()
            np.savetxt(csvbuf,np.column_stack([t,h]),delimiter=',',header='time_s,D_N,L_N,Cm_z_minus52mm',comments='',fmt='%.17g')
            z.writestr(name+'.csv',csvbuf.getvalue())
        if not rows:return
        checks=compare(rows)
        report=dict(cases=rows,comparisons=checks,ledger=ledger,
            description='A07 • 14 m/s • 8 degrees • final 0.4 s • pitch reference (0.079, 0, -0.052) m • diagnostics only')
        z.writestr('report.json',json.dumps(report,indent=2,allow_nan=False))
        z.writestr('README.txt','Means and parity subsets use (0.6,1] s. Windows split at 0.8 s. All force samples included. Stride16 also includes the final step. No design ranking.')
    buf=data.getvalue()
    path=folder/'Osprey-A07-results.zip'
    partial=path.with_suffix('.tmp')
    partial.write_bytes(buf);os.replace(partial,path)
    if path.read_bytes()!=buf:raise IOError('Bundle verification failed')
    store(folder/'report.json',report)
    for k,r in checks.items():
        print(k,'minus',r['first'],'[D N, L N, Cm]',np.round(r['delta'],6),'•', 'screen passed' if r['consistent'] else 'hold for review')
    print('Download',path,flush=True)
    return report
def device_info(cp):
    # Use the visible device as mapped by CUDA, which may differ from nvidia-smi order.
    rt=cp.cuda.runtime
    if rt.getDeviceCount()<1:
        raise RuntimeError('No CUDA GPU visible. Select a GPU runtime in Colab.')
    cp.cuda.Device(0).use()
    props=rt.getDeviceProperties(0)
    name=props['name']
    if isinstance(name,bytes):name=name.decode(errors='replace').rstrip(chr(0))
    major,minor=int(props['major']),int(props['minor'])
    if major<6:
        raise RuntimeError(f'{name} has compute capability {major}.{minor}. Double-precision atomicAdd requires 6.0 or later.')
    free,total=rt.memGetInfo()
    return dict(gpu=str(name),capability=f'{major}.{minor}',free_bytes=int(free),total_bytes=int(total),
                cupy=cp.__version__,runtime=int(rt.runtimeGetVersion()),
                driver=int(rt.driverGetVersion()),numpy=np.__version__,python=sys.version)

def preflight():
    for name,(mm,n,dtype) in CASES.items():
        m,_,_=geometry(mm)
        params,scale=parameters(name)
        assert np.isclose(np.hypot(*params[:2])*params[-1]*n,14)
        assert np.dtype(dtype).type(params[2])>.5
        h=np.tile(REF,(n,1))
        assert analyse(name,h)['passed']
        h[::2,0]+=2.;h[1::2,0]-=2.
        r=analyse(name,h)
        assert abs(r['mean'][0]-REF[0])<.001 and abs(r['stride16_minus_all'][0])>1.9
        assert not r['passed']
        print(f'{name:<10s} {mm} mm   {n:,} steps   {1e6/n:6.3f} µs   {dtype}   {m.size/1e6:.2f} M cells')
    print('CPU preflight passed • geometry, time scaling, window means and alternating-force detection.')

def run(mode,rate,prior,setup,limit,start,drive_base='/content/drive'):
    if mode=='preflight':return preflight()
    from google.colab import drive,runtime
    parent=Path(drive_base)/'MyDrive/Osprey/Colab-100CU-v1'
    folder=parent/'A07-diagnostics-v2'
    if mode=='review':
        drive.mount(drive_base,force_remount=False)
        report=load(folder/'report.json')
        for r in report['cases'].values():describe(r)
        print(report['comparisons'])
        print('Saved ZIP',folder/'Osprey-A07-results.zip')
        plot_report(folder,report)
        return
    if mode not in MODES:raise ValueError('Select a listed mode')
    timer=None;meter=None;mounted=False;locked=threading.Lock()
    def release():
        if not locked.acquire(False):return
        try:
            print('Requesting Colab runtime deletion. Verify disconnection.',flush=True)
            runtime.unassign()
        except Exception:
            print('Disconnect and delete the runtime manually now.',flush=True)
            locked.release()
    def arm(t):
        nonlocal timer
        if timer:timer.cancel()
        if t<=0:raise Pause('Insufficient time in budget.')
        timer=threading.Timer(t,release);timer.daemon=True;timer.start()
    try:
        if not all(map(math.isfinite,[rate,prior,setup,limit])) or not (rate>0 and 0<=prior<95 and setup>=3 and 0<limit<=10):
            raise ValueError('Check CU/h, prior CU, setup minutes and session ceiling.')
        prior=max(prior,1.13)
        arm(min(limit,95-prior)*3600/(rate*1.2)-setup*60-(time.monotonic()-start))
        drive.mount(drive_base,force_remount=False);mounted=True
        if (parent/'experiment.json').exists() and load(parent/'experiment.json')['id']!=OLD:
            raise ValueError('Unrecognized experiment folder. Refusing to mix budgets.')
        if folder.exists() and not (parent/'budget.json').is_file():raise ValueError('Missing original ledger.')
        parent.mkdir(parents=True,exist_ok=True)
        stage='calibration' if mode in ('paired','baseline') else 'resolution'
        meter=Meter(parent,stage,rate,start,extra=prior,setup=setup*60,limit=limit)
        arm(meter.remaining());meter.guard()
        folder.mkdir(exist_ok=True)
        print(meter.report(),flush=True)
        if mode in ('precision','mesh') and not (folder/'half_dt/result.json').exists():
            raise Pause('Run paired first to provide the matched half-step control.')
        if mode in ('precision','mesh'):read_result(folder/'half_dt/result.json','half_dt')
        import cupy as cp
        info=device_info(cp)
        meter.session.update(runtime=info,diagnostic=mode)
        meter.commit()
        print(info['gpu'],info['capability'],round(info['free_bytes']/1e9,2),'GB free',flush=True)
        for name in MODES[mode]:
            meter.guard()
            if (folder/name/'result.json').exists():
                describe(read_result(folder/name/'result.json',name)[1]);continue
            r=run_case(folder/name,name,meter,GPU(cp,name))
            describe(r)
            export(folder,meter.book)
        print('Diagnostic finished. No search or follow-on job scheduled.')
    except Pause as e:print('Paused •',e)
    except Exception as e:
        if meter and folder.exists():store(folder/'last_error.json',dict(mode=mode,error=str(e),traceback=traceback.format_exc()))
        raise
    finally:
        try:
            if meter:
                print(meter.report(),flush=True)
                meter.finish()
                if folder.exists():export(folder,meter.book)
        finally:
            try:
                if mounted:drive.flush_and_unmount()
            finally:
                release()
                if timer:timer.cancel()

def plot_report(folder,report):
    import matplotlib.pyplot as plt
    cases=list(report['cases'])
    fig,axes=plt.subplots(3,len(cases),sharex=True,squeeze=False,
                          figsize=(max(7,4.6*len(cases)),7.5),layout='constrained')
    for j,name in enumerate(cases):
        h,r=read_result(folder/name/'result.json',name)
        # Display non-overlapping 64-step means. Each includes 32 odd and 32 even samples.
        n=len(h)//64
        y=h[:n*64].reshape(n,64,3).mean(1)
        x=(np.arange(n)*64+32.5)/len(h)
        for i in range(3):
            a=axes[i,j]
            a.axvspan(.6,.8,color='#e4f2f2')
            a.axvspan(.8,1,color='#d2e4ed')
            a.axhline(REF[i],color='#1c405c',ls='--',label='OpenFOAM')
            a.plot(x[x>.05],y[x>.05,i],color=['#b5561a','#057865','#725397'][i],lw=1.2)
            a.set_xlim(.05,1)
            if i==0:a.set_title(name)
            if i==2:a.set_xlabel('Time (s)')
            if j==0:a.set_ylabel(['Drag (N)','Lift (N)','Pitch coefficient'][i])
    fig.suptitle('A07    /    64-step means after 0.05 s    •    Dashed lines show OpenFOAM')
    plt.show()
