"""Hosted notebook entry. GPU modes are opt-in. No overnight launch in this build."""
from record import *
import sys,gc,threading,traceback,math
OLD='bd98bc8f9f1fa70505a85431cc19e7c07462dc3b76019ca9e1d73a2da60d9ece'
def run_id():
    h=hashlib.sha256()
    for file in ('surface.npz','grid.py','flow.py','air.cu','controls.json','cases.py','record.py'):
        h.update((ROOT/file).read_bytes())
    # v1 included launch.py. Preserve the old manifest only for identical solver and report inputs.
    if h.hexdigest()=='972ab5941880aa7a6d09812c353ce3bd67675b7a22742d03ab5f305724551a5b':
        return 'bd2873e817e6f7ba32741980ff6128bf9386b97c4333c88c442bd98a821c9e86'
    return h.hexdigest()

def describe(rep):
    for name,r in rep['cases'].items():
        print(f"{name:10s}  drag {r['mean'][0]:.3f} N   lift {r['mean'][1]:.3f} N   Cm {r['mean'][2]:+.4f}   {r['elapsed_s']:.1f} s")
    d=rep['decision']
    print(d['status'],'•',', '.join(d['reasons']) or 'Check the measured drag floor before launching a search.')
    if d['drag_resolution_guard_N'] is not None:print('Empirical drag guard',round(d['drag_resolution_guard_N'],4),'N')
    print('No automatic search. Design convergence credit 0/2.',flush=True)

def plot(folder,rep):
    import matplotlib.pyplot as plt
    fig,axes=plt.subplots(3,1,figsize=(10,7),sharex=True,layout='constrained')
    for name in rep['cases']:
        h,_=read_case(folder/(name+'.npz'))
        y=h.reshape(200,-1,3).mean(1)
        for i,ax in enumerate(axes):ax.plot((np.arange(200)+.5)/200,y[:,i],label=name,lw=1.2)
    for ax,key,label in zip(axes,['D','L','Cm'],['Drag (N)','Lift (N)','Pitch coefficient']):
        ax.axhline(REF['A07'][key],ls='--',c='#213857',label='A07 OpenFOAM')
        ax.axvspan(.6,1,color='gray',alpha=.08);ax.set_xlim(.05,1)
        ax.set_ylabel(label)
    axes[0].legend(ncol=3);axes[2].set_xlabel('Simulated seconds')
    fig.suptitle('FP64 open-air tests   /   5 ms means after startup')
    plt.show()

def solve(name,ops,meter,folder,device,period=480):
    t0=time.monotonic()
    factor,mm,case=JOBS[name];angle=REF[case]['angle']
    meter.guard(235)
    print(f'Preparing {name} • {case} • {factor}× domain • {mm} mm near aircraft',flush=True)
    gs,info=prepare(name)
    xp=ops.xp
    if xp is not np:
        xp.get_default_memory_pool().free_all_blocks()
        free=xp.cuda.runtime.memGetInfo()[0]/1e9
        if free<info['vram_GB']:raise MemoryError(f"Need {info['vram_GB']:.2f} GB free, saw {free:.2f} GB")
    meter.guard(215)
    s=Stepper(gs,ops,angle=angle)
    h=np.empty((s.steps,3))
    path=folder/name
    state=Resume(path,info['digest'])
    k,prior=state.restore(s,h)
    print(f"{s.steps:,} FP64 samples • {1e6/s.steps:.3f} µs • {info['snapshot_GB']:.2f} GB per snapshot",flush=True)
    initial=k;last=start=time.monotonic();logged=0
    def save():
        meter.commit(210)
        state.save(s,k,h,prior+time.monotonic()-t0)
    while k<11000:
        try:meter.guard(195)
        except Pause:
            if k>initial and meter.remaining()>70:save()
            raise
        count=min(64//s.batch,11000-k)
        y=s.advance(count)
        if k==0 and name!='control':
            anchors=np.loadtxt(ROOT/('fine_start.csv' if mm==3 else 'air2_start.csv'),delimiter=',')
            np.testing.assert_allclose(y[:len(anchors)],anchors,atol=1e-5,rtol=1e-6,
                    err_msg='GPU startup does not match CPU replay. Stop.')
            print('FP64 startup matches the local aircraft replay.',flush=True)
        h[k*s.batch:(k+count)*s.batch]=y;k+=count
        now=time.monotonic()
        eta=(now-start)*(11000-k)/(k-initial)
        if now-logged>25 or k==11000:
            print(f'{name} {100*k/11000:5.1f}% | {meter.report()}',flush=True)
            logged=now
        if k<11000 and now-last>=period and eta>120 and meter.remaining()>300:
            save();last=time.monotonic()
    info.update(design=case,angle_deg=angle,domain_multiplier=factor,finest_mm=mm,device=device,elapsed_s=prior+time.monotonic()-t0)
    r=finish(folder,name,h,info)
    state.retire()
    return r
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


def diagnose(folder):
    print('Checking saved files only •',folder)
    def read(path):
        if not path.exists():return {}
        try:return load(path)
        except Exception as exc:
            print('Cannot read',path.name,exc)
            return {}
    err=read(folder/'last_error.json')
    if err:
        print('Last saved error (may be from an earlier attempt)',err.get('utc',''),err.get('phase',''))
        print(err.get('traceback') or err.get('error'))
    else:
        print('No saved error found. Early setup failures and abrupt disconnects may leave no error file.')
    book=read(folder.parent/'budget.json')
    if book:
        print('Saved CU estimates by stage',book.get('spent'),'• adjustment',book.get('adjustment'))
        if book.get('sessions'):
            last=book['sessions'][-1]
            print('Last ledger entry',last.get('utc'),last.get('stage'),'• finalized',last.get('finalized'))
    else:print('No readable ledger. Check which Google account is mounted before resuming.')
    manifest=read(folder/'run.json')
    if manifest:print('Solver manifest matches',manifest.get('id')==run_id())
    print('Case files on Drive', [key for key in JOBS if (folder/(key+'.npz')).exists()])
    report=read(folder/'report.json')
    if report:describe(report)
    print('Diagnosis complete. No simulation or Drive writes requested.')

def run(mode,rate,prior,setup,limit,start,drive_base='/content/drive',auto_disconnect=True):
    if mode=='preflight':return preflight()
    from google.colab import drive,runtime
    parent=Path(drive_base)/'MyDrive/Osprey/Colab-100CU-v1'
    folder=parent/'Open-air-FP64-v1'
    if mode=='diagnose':
        drive.mount(drive_base,force_remount=False)
        return diagnose(folder)
    if mode=='review':
        drive.mount(drive_base,force_remount=False)
        rep=load(folder/'report.json');describe(rep)
        if rep['cases']:plot(folder,rep)
        print('Download',folder/'Osprey-open-air-results.zip')
        return
    if mode not in ('test','domain','fine'):raise ValueError('Unknown mode')
    meter=timer=None
    can_write=False
    lock=threading.Lock()
    phase='settings check'
    def release(reason):
        if not lock.acquire(False):return
        try:
            print(reason,'• Requesting Colab runtime deletion. Verify disconnection.',flush=True)
            runtime.unassign()
        except Exception as exc:
            print('Disconnect and delete the runtime manually.',exc,flush=True)
            lock.release()
    try:
        if not math.isfinite(rate) or rate<=0:
            raise ValueError('Set CU_PER_HOUR in Step 1 to the current positive rate shown by Colab, then run all.')
        if not all(map(math.isfinite,[prior,setup,limit])) or not (0<=prior<95 and setup>=3 and 0<limit<=20):
            raise ValueError('Step 1 requires 0 ≤ PRIOR_CU < 95, SETUP_MINUTES ≥ 3 and 0 < SESSION_CU ≤ 20.')
        if min(limit,95-prior)*3600/(rate*1.2)-setup*60-(time.monotonic()-start)<=240:
            raise ValueError('Insufficient session or total budget for setup and the four-minute shutdown reserve. Check Step 1 and rerun all.')
        phase='Drive mount'
        print('Mounting Drive • approve access in Colab.',flush=True)
        drive.mount(drive_base,force_remount=False)
        phase='Drive folder and manifest checks'
        parent.mkdir(parents=True,exist_ok=True)
        if (parent/'experiment.json').exists() and load(parent/'experiment.json')['id']!=OLD:
            raise ValueError('Different experiment in this folder.')
        if folder.exists() and not (parent/'budget.json').exists():raise ValueError('Ledger missing. Reconcile with Colab.')
        manifest=folder/'run.json'
        if manifest.exists() and load(manifest)['id']!=run_id():raise ValueError('Different solver version. Do not combine histories.')
        if folder.exists() and not manifest.exists() and any(folder.iterdir()):raise ValueError('Missing run manifest.')
        folder.mkdir(exist_ok=True)
        phase='budget check'
        meter=Meter(parent,'resolution',rate,start,extra=prior,setup=setup*60,limit=limit)
        store(manifest,dict(id=run_id(),mode=mode))
        can_write=True
        print(f'Entered {rate:g} CU/h • session ceiling {limit:g} CU • 20% margin',flush=True)
        print(meter.report(),flush=True)
        if meter.remaining()<=240:
            raise ValueError('Insufficient budget after setup. Check the resolution allocation, session ceiling and prior spending.')
        phase='CuPy import and GPU detection'
        import cupy as cp
        device=device_info(cp)
        print(device['gpu'],'•',round(device['free_bytes']/1e9,2),'GB free',flush=True)
        previous=[r['CU_hour'] for r in meter.book['sessions'][:-1] if r.get('runtime',{}).get('gpu')==device['gpu']]
        if previous and rate<max(previous)*.75:
            print('WARNING • entered rate far below an earlier rate on this GPU. Verify Colab charges now.',flush=True)
        meter.session.update(runtime=device,diagnostic='open-air-'+mode);meter.commit()
        timer=threading.Timer(max(0,meter.remaining()),release,args=('Estimated CU deadline reached',))
        timer.daemon=True
        timer.start()
        reason='Selected sequence finished'
        try:
            phase='GPU startup check'
            ops=Ops(cp);smoke(ops)
            names={'test':list(JOBS),'domain':['air2','air3'],'fine':['fine']}[mode]
            phase='saved result checks'
            rep=review(folder,meter.book)
            for name in names:
                if name in rep['cases']:
                    print('Reusing verified result',name);continue
                if name=='control' and not rep['decision']['ready_for_control']:
                    print('C2 skipped because A07 failed validation.');break
                phase='simulation of '+name
                solve(name,ops,meter,folder,device)
                gc.collect();cp.get_default_memory_pool().free_all_blocks()
                phase='publishing '+name
                rep=review(folder,meter.book,True);describe(rep)
        except Pause as exc:
            if meter.remaining()>240:raise
            reason='Budget cutoff'
            print('Paused •',exc,flush=True)
        phase='saving the final ledger and results'
        meter.finish()
        rep=review(folder,meter.book,True)
        print('Ledger estimate including shutdown',round(sum(meter.book['spent'].values())+meter.book['adjustment'],3),'CU')
        describe(rep)
        if auto_disconnect or reason=='Budget cutoff':
            phase='Drive flush'
            drive.flush_and_unmount()
            release(reason)
        else:
            print(reason,'• Runtime still attached. Disconnect and delete it manually to stop charges.',flush=True)
    except (Exception,KeyboardInterrupt) as exc:
        if timer:timer.cancel()
        detail=traceback.format_exc()
        print(f'Osprey stopped during {phase} • {type(exc).__name__} • {exc}',flush=True)
        print('Automatic shutdown cancelled. Copy the error and disconnect and delete any active GPU runtime to stop charges.',flush=True)
        if meter and not meter.closed:
            try:meter.finish()
            except Exception as secondary:
                can_write=False
                print('Could not finalize the ledger.',secondary,flush=True)
        if can_write:
            try:
                store(folder/'last_error.json',dict(phase=phase,mode=mode,error=str(exc),traceback=detail,
                     utc=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())))
                print('Saved',folder/'last_error.json',flush=True)
            except Exception as secondary:print('Could not save the error on Drive.',secondary,flush=True)
        raise
    finally:
        if timer:timer.cancel()
