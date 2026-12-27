"""One-second GPU experiments. Schedules are finite and each paid stage is opt-in."""
import hashlib,time,json,sys,math,csv,os,shutil
from pathlib import Path
import numpy as np
from mesh import population,raster
from ledger import Meter,Fields,Pause,store,load,CAPS
U0=14.
CONTROL=('A07','C2')
def key_of(d):
    return hashlib.sha256(json.dumps(d,sort_keys=True).encode()).hexdigest()
def condition(dx,u):
    steps=math.ceil(U0/(dx*u))
    return steps,U0/(steps*dx)
def job(n,dx=.008,u=.055):
    return (n,dx,u)
def tag(j):
    return '%s_%gmm_%g'% (j[0],j[1]*1000,j[2])
def plane_scale(alpha,dx,speed):
    a=math.radians(alpha);c=math.cos(a);s=math.sin(a)
    scale=2*1.204*(U0/speed)**2*dx**2
    return scale*np.array([[c,s,0],[-s,c,0],[0,0,1/(47.78676*.226815)]])
def summarize(hist):
    h=np.asarray(hist,float)
    if len(h)<12 or not np.isfinite(h).all():raise ValueError('Missing or nonfinite force samples')
    w=h[(h[:,0]>.6)&(h[:,0]<=.8),1:]
    v=h[h[:,0]>.8,1:]
    if min(len(w),len(v))<3:raise ValueError('Insufficient final-window samples')
    drag,lift,cm=np.vstack((w,v)).mean(0)
    dd,dl,dm=np.abs(w.mean(0)-v.mean(0))
    return dict(D=float(drag),L=float(lift),Cm=float(cm),driftD=float(dd),driftL=float(dl),driftCm=float(dm),
        stable=bool(drag>0 and lift>0 and dd<.05*drag and dl<.05*lift and dm<.02),
        adjusted=float(drag+.2085658574*(37.33-lift)))

# The CUDA kernel and raw disk records use (0.079,0,0). Translate the moment
# of each sample to the OpenFOAM CofR before making *any* comparisons.
def referenced(r):
    origin=r.get('moment_z_m',0.)
    if origin==-.052:return r
    if origin!=0.:raise ValueError('Unknown moment reference')
    a=math.radians(r['design']['angle'])
    h=np.array(r['history'],dtype=float,copy=True)
    if h.ndim!=2 or h.shape[1]!=4:raise ValueError('Expected t, D, L, Cm samples')
    fx=h[:,1]*math.cos(a)-h[:,2]*math.sin(a)
    h[:,3]+=.052*fx/(47.78676*.226815)
    return {**r,**summarize(h),'history':h.tolist(),'moment_z_m':-.052}

def window_checks(r):
    return {k:(r['drift'+k],limit) for k,limit in
            [('D',.05*r['D']),('L',.05*r['L']),('Cm',.02)]}

def diagnostic(r,ref):
    print(f"{r['case']} at {r['design']['angle']:.4f} deg | {r['elapsed_s']:.1f} wall s")
    print('                 Mean       Reference     Drift      Limit    Window    Reference check')
    for k,(drift,limit) in window_checks(r).items():
        match=abs(r[k]-ref[k])<.06 if k=='Cm' else abs(r[k]/ref[k]-1)<=dict(L=.20,D=.25)[k]
        print(f"{k:<6} {r[k]:14.5f} {ref[k]:14.5f} {drift:10.5f} {limit:10.5f}    {'PASS' if drift<limit else 'FAIL'}      {'PASS' if match else 'FAIL'}")

def audit(root,experiment):
    # Read-only. Never write to the user's ledger or change the stored raw history.
    if not (root/'experiment.json').is_file():
        raise FileNotFoundError('Experiment missing. Use the Drive account that ran calibration.')
    if load(root/'experiment.json')['id']!=experiment:raise ValueError('Different experiment ID')
    refs=load(Path('controls.json'))
    print('Read-only review | D and L in N | Cm about (0.079, 0, -0.052) m')
    print('Drift compares means over (0.6,0.8] and (0.8,1.0] s.')
    for k in CONTROL:
        j=job(k)
        raw=load(root/tag(j)/'done.json')
        if raw['key']!=key_of([j,refs[k],experiment,condition(*j[1:])[0]]):
            raise ValueError('Incompatible result '+k)
        r=referenced(raw)
        diagnostic(r,refs[k])
        print('Original Cm at z=0',round(raw['Cm'],5),'| original windows',raw['stable'])
    print('No GPU jobs launched. Original results and budget preserved.')


class GPU:
    def __init__(self,cp):
        self.cp=cp
        self.kernel=cp.RawKernel(Path('lbm.cu').read_text(),'advance',options=('--std=c++14',))
        self.kernel.compile()
    def allocate(self,mask,x0,z0,dx,u,alpha):
        cp=self.cp
        cp.get_default_memory_pool().free_all_blocks()
        free,_=cp.cuda.runtime.memGetInfo()
        if free<mask.size*160+1_000_000_000:raise MemoryError('GPU memory check failed')
        self.solid=cp.asarray(mask)
        self.a=cp.empty((19,mask.size),dtype=cp.float32);self.b=cp.empty_like(self.a)
        self.flag=cp.zeros(1,cp.int32);self.force=cp.zeros(3,cp.float64)
        self.grid=((mask.size+255)//256,)
        angle=math.radians(alpha)
        self.params=tuple(np.int32(n) for n in mask.shape[::-1])+tuple(np.float32(x) for x in (
            u*math.cos(angle),u*math.sin(angle),.5+3*1.51e-5*u/(U0*dx),dx,x0,z0))
    def launch(self,sample=False,init=False):
        self.kernel(self.grid,(256,),(self.a,self.b,self.solid,*self.params,self.force,np.int32(sample),np.int32(init),self.flag))
        self.a,self.b=self.b,self.a
    def advance(self,n):
        self.force.fill(0)
        for i in range(n):self.launch(i==n-1)
        out=self.force.get()
        if self.flag.item() or not np.isfinite(out).all():
            raise FloatingPointError('LBM unstable. Speed or density limit exceeded. Stop for review.')
        return out
    def copy(self,x):return x.get()
    def put(self,x,v):x.set(np.array(v,copy=True))
    def release(self):
        self.solid=self.a=self.b=self.flag=self.force=None
        self.cp.get_default_memory_pool().free_all_blocks()
    def smoke(self):
        mask=np.zeros((24,14,40),np.uint8)
        self.allocate(mask,-.10,-.096,.008,.055,0.)
        self.launch(init=True);a=self.a.copy()
        if np.any(self.advance(30)) or float(self.cp.max(self.cp.abs(a-self.a)))>3e-6:raise ValueError('CUDA free-stream test failed')
        self.release();mask[10:14,:5,15:19]=1
        self.allocate(mask,-.1,-.096,.008,.055,0.)
        self.launch(init=True)
        f=self.advance(1)
        if not (f[0]>0 and abs(f[1])<1e-5):raise ValueError('CUDA force sign test failed')
        self.advance(100);self.release()
        print('CUDA smoke tests passed.')

def run_case(j,design,root,fingerprint,meter,backend,mesh=raster,checkpoint_s=300):
    name,dx,u=j;steps,u=condition(dx,u);t0=time.monotonic()
    key=key_of([j,design,fingerprint,steps])
    folder=root/tag(j);dest=folder/'done.json'
    if dest.exists():
        r=load(dest)
        if r['key']!=key:raise ValueError('Incompatible completed result')
        print('Reusing',tag(j));return referenced(r)
    meter.guard()
    mask,x0,z0=mesh(design['p'],dx)
    fieldkey=key_of([key,hashlib.sha256(mask).hexdigest()])
    print(f'{tag(j)} | {mask.size/1e6:.2f} M cells | {steps:,} steps | {steps*dx*u/U0:.4f} s | one field {76*mask.size/1e9:.2f} GB')
    scale=plane_scale(design['angle'],dx,u)
    backend.allocate(mask,x0,z0,dx,u,design['angle'])
    fields=Fields(folder,fieldkey,backend.a.shape)
    hist=[];step=0;prior=0.;last=time.monotonic();reported=0.
    try:
        r=fields.restore(backend.a,backend.put)
        if r is not None:
            step,hist,prior=r['step'],r['history'],r['seconds']
            if not 0<step<steps or abs(hist[-1][0]-step/steps)>1e-12:raise ValueError('Corrupt progress')
            print('Restored step',step)
        else:backend.launch(init=True)
        start_step=step;runstart=time.monotonic()
        def save():
            meter.commit(180)
            fields.save(backend.a,step,hist,prior+time.monotonic()-t0,backend.copy)
            print('Drive field checkpoint',step,flush=True)
        while step<steps:
            try:meter.guard()
            except Pause:
                if step>start_step and meter.remaining()>30:save()
                raise
            count=min(16,steps-step)
            force=scale@backend.advance(count)
            step+=count
            hist.append([step/steps,*force.tolist()])
            now=time.monotonic()
            if now-reported>20 or step==steps:
                eta=(now-runstart)*(steps-step)/(step-start_step)
                print(f'{tag(j)} {step/steps:.1%} | ETA {eta:.0f} s | {meter.report()}',flush=True)
                reported=now
            if now-last>=checkpoint_s and step<steps and meter.remaining()>165:
                save();last=time.monotonic()
        stats=summarize(hist)
        seconds=prior+time.monotonic()-t0
        result=dict(**stats,key=key,case=tag(j),name=name,design=design,dx=dx,speed_lattice=u,
                    steps=steps,dt_s=1/steps,elapsed_s=seconds,domain=list(mask.shape),history=hist)
        store(dest,result)
        result=referenced(result)
        stats=result
        if name in CONTROL:diagnostic(result,design)
        fields.retire()
        print(f"{tag(j)} D {stats['D']:.3f} N, L {stats['L']:.3f} N, Cm {stats['Cm']:+.4f}, windows stable {stats['stable']}")
        return result
    finally:backend.release()

def plan(stage,designs,done):
    if stage=='calibration':return [job(k) for k in CONTROL]
    if stage=='resolution':
        return [job(k,dx,u) for dx,u in [(.008,.04),(.006,.055)] for k in CONTROL]
    if stage=='search':return [job(k,.006) for k in designs if k not in CONTROL]
    ranked=[r for r in done if r['name'] not in CONTROL and r['stable'] and abs(r['L']-37.33)<=3.733 and r['dx']==.006]
    if not ranked:raise Pause('No stable, near-load candidate to validate.')
    best=min(ranked,key=lambda r:r['adjusted'])
    return [job(k,.005) for k in ('A07',best['name'])]

def gates(designs,rows):
    done={r['case']:r for r in rows}
    a=[job(n) for n in CONTROL]
    b=plan('resolution',designs,[])
    def plausible(r):
        ref=designs[r['name']]
        return r['stable'] and abs(r['L']/ref['L']-1)<=.20 and abs(r['D']/ref['D']-1)<=.25 and abs(r['Cm']-ref['Cm'])<.06
    result={'calibration':'open','resolution':'needs calibration runs','search':'needs control checks','validation':'needs completed search'}
    if all(tag(j) in done for j in a):
        result['resolution']='open'
        if not all(plausible(done[tag(j)]) for j in a):
            result['search']='blocked by calibration discrepancy'
        if all(tag(j) in done for j in a+b):
            result['search']='blocked by control discrepancy'
            ok=all(plausible(done[tag(j)]) for j in a+b)
            for j in b:
                r=done[tag(j)];ref=done[tag(job(j[0]))]
                ok=ok and all(abs(r[k]/ref[k]-1)<=.10 for k in ('D','L'))
            if ok:
                result['search']='open'
                if all(tag(j) in done for j in plan('search',designs,[])):result['validation']='open'
    return result

def results(root):
    return [referenced(load(p)) for p in sorted(root.glob('*/done.json'))]

def report(root,designs):
    rows=results(root);g=gates(designs,rows)
    if rows:
        with open(root/'summary.csv.partial','w',newline='') as f:
            w=csv.writer(f);w.writerow(['case','angle_deg','D_N','L_N','Cm','D_adjusted_N','stable','D_drift_N','L_drift_N','Cm_drift','moment_z_m','seconds','control_D_error_pct','control_L_error_pct'])
            for r in rows:
                ref=designs[r['name']]
                err=[100*(r[k]/ref[k]-1) for k in ('D','L')] if r['name'] in CONTROL else ['','']
                w.writerow([r['case'],ref['angle'],r['D'],r['L'],r['Cm'],r['adjusted'],r['stable'],r['driftD'],r['driftL'],r['driftCm'],r['moment_z_m'],r['elapsed_s'],*err])
        os.replace(root/'summary.csv.partial',root/'summary.csv')
    store(root/'gates.json',g)
    from review import review
    review(root,rows,g,designs)
    return g

def campaign(root,stage,designs,fingerprint,meter,backend):
    manifest=root/'experiment.json'
    if manifest.exists() and load(manifest)['id']!=fingerprint:raise ValueError('Experiment ID changed. Do not mix outputs.')
    store(manifest,dict(id=fingerprint,designs=designs))
    gate=report(root,designs)
    if gate[stage]!='open':raise Pause(gate[stage])
    jobs=plan(stage,designs,results(root))
    meter.guard()
    backend.smoke()
    for j in jobs:
        run_case(j,designs[j[0]],root,fingerprint,meter,backend)
        report(root,designs)
    print('Stage complete. Gates:',report(root,designs))
