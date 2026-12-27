"""Entry points for hosted Colab. A preflight needs no Google account or GPU."""
import os,sys,math,time,threading,tempfile,traceback
from pathlib import Path
from ledger import *
from pilot import GPU,campaign,population,report,results,raster,condition,plan

def preflight():
    from cpu_check import cpu_test
    from contextlib import redirect_stdout
    import io
    from tests import main
    with redirect_stdout(io.StringIO()) as out:main()
    print(out.getvalue().splitlines()[0])
    print(out.getvalue().splitlines()[-1])
    designs=population()
    print('6 mm screening geometry  •  A07, C2, three cluster winners and random controls')
    for name,d in designs.items():
        m,_,_=raster(d['p'],.006)
        print(f"{name:<9} {d['angle']:6.3f}°   solid cells {int(m.sum()):,}   row {d.get('index','control')}")
    print('CPU preflight complete. No GPU timings or flight results inferred.')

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

def colab_run(stage,rate,prior,setup,start,fingerprint,drive_base='/content/drive'):
    if stage not in CAPS:raise ValueError('Unknown GPU stage')
    from google.colab import drive,runtime
    if not math.isfinite(rate) or rate<=0:raise ValueError('Set CU_PER_HOUR to the current positive Colab rate. Release an idle GPU manually.')
    if not math.isfinite(prior) or not 0<=prior<100:raise ValueError('Check PRIOR_CU.')
    if not math.isfinite(setup) or setup<3:raise ValueError('Allow at least 3 minutes of initial overhead.')
    meter=None;timer=None;mounted=False;lock=threading.Lock()
    def release():
        if not lock.acquire(blocking=False):return
        try:
            print('Requesting Colab disconnect and deletion of this hosted runtime. Verify disconnection in Colab.',flush=True)
            runtime.unassign()
        except Exception:
            print('Automatic release failed. Use Runtime → Disconnect and delete runtime now.',flush=True)
            lock.release()
    def arm(seconds):
        nonlocal timer
        if timer:timer.cancel()
        if seconds<=0:raise Pause('No estimated time left. Check the ledger and displayed rate.')
        timer=threading.Timer(seconds,release);timer.daemon=True;timer.start()
    try:
        # Covers mounting or CUDA initialisation stalls as well as solver time.
        arm(min(CAPS[stage],95-prior)*3600/(1.2*rate)-setup*60-(time.monotonic()-start))
        print('Selected',stage,'• estimated stage ceiling',CAPS[stage],'CU •',rate,'CU/h before buffer')
        drive.mount(drive_base,force_remount=False)
        mounted=True
        root=Path(drive_base)/'MyDrive/Osprey/Colab-100CU-v1'
        root.mkdir(exist_ok=True,parents=True)
        meter=Meter(root,stage,rate,start,extra=prior,setup=setup*60)
        print('Results',root);print(meter.report(),flush=True)
        arm(meter.remaining())
        meter.guard()
        designs=population()
        # Require a working CuPy distribution from the Colab runtime.
        try:import cupy as cp
        except ImportError as e:
            raise RuntimeError('Choose a supported Colab GPU runtime with CuPy installed. No CPU fallback.') from e
        info=device_info(cp)
        meter.session['runtime']=info;meter.commit()
        print('CUDA device',info['gpu'],'• capability',info['capability'],'•',round(info['free_bytes']/1e9,2),'GB free')
        print(info,flush=True)
        meter.guard()
        try:
            backend=GPU(cp)
        except Exception as exc:
            raise RuntimeError('CUDA kernel compilation failed on '+info['gpu']+
                '. Check the Colab CuPy and CUDA runtime versions. '+str(exc)) from exc
        campaign(root,stage,designs,fingerprint,meter,backend)
    except Pause as e:
        print('Paused:',e)
    except Exception as e:
        if meter:
            store(root/'last_error.json',dict(stage=stage,error=str(e),traceback=traceback.format_exc()))
        raise
    finally:
        try:
            if meter:
                print(meter.report())
                meter.finish()
                if "designs" in locals() and (root/"experiment.json").exists() and load(root/"experiment.json")["id"]==fingerprint:report(root,designs)
            if mounted:drive.flush_and_unmount()
        finally:
            release()
            if timer:timer.cancel()
