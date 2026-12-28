def single(command,env,folder,case):
    template(case['n']) # One-time template download is outside each measured interval.
    t0=time.monotonic()
    key=case['id']
    log=WORK/'active.log'
    elapsed=0.
    histories=[]
    logs=[]
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        d=Path(tmp)/'mesh'
        notice('Preparing mesh and initial conditions')
        prepare(d,case,80)
        for n in (80,160):
            if n==160:
                ctl=d/'system/controlDict'
                ctl.write_text(ctl.read_text().replace('endTime 80;', 'endTime 160;'))
                (d/'postProcessing').rename(d/'first-block')
            notice('Starting iterations 1–80' if n==80 else 'Restarting from iteration 80 for the final block')
            tick=time.monotonic()
            txt=run_solver(command,env,d,log,key[:7]+' to '+str(n),offset=n-80)
            elapsed+=time.monotonic()-tick
            logs.append(txt)
            fp64(d,n)
            histories.append(readloads(d,80,n-80))
            if _panel:
                _panel.samples=np.concatenate(histories).tolist()
                _panel.show('First block verified' if n==80 else 'Checking convergence and saving case')
        txt='\n'.join(logs)
        history=np.concatenate(histories)
        result=assess(case,history,txt)
        dest=folder/(key+'.zip')
        with zipfile.ZipFile(dest.with_suffix('.partial'),'w',zipfile.ZIP_DEFLATED) as z:
            z.writestr('solver.log',txt)
            s=io.StringIO()
            np.savetxt(s,history,delimiter=',',header='iteration,D_N,L_N,Cm',comments='')
            z.writestr('loads.csv',s.getvalue())
        dest.with_suffix('.partial').replace(dest)
    result.update(wall_s=time.monotonic()-t0,solver_s=elapsed)
    write(folder/(key+'.json'),result)
    return result

def resume_row(folder,case):
    f=folder/(case['id']+'.json')
    zipname=f.with_suffix('.zip')
    if f.is_file() and zipname.is_file():
        try:
            data=load(f)
            if all(data[k]==v for k,v in case.items()):
                with zipfile.ZipFile(zipname) as z:
                    if z.testzip() is None:
                        hist=np.loadtxt(io.BytesIO(z.read('loads.csv')),delimiter=',',skiprows=1)
                        check(hist.shape==(160,4) and np.array_equal(hist[:,0],np.arange(1,161)) and np.isfinite(hist).all(),'Invalid cached trace')
                        txt=z.read('solver.log').decode()
                        check(txt.count('(cuda backend)')>=2,'Cached backend mismatch')
                        return dict(**assess(case,hist,txt),wall_s=float(data['wall_s']),solver_s=float(data['solver_s']))
        except (KeyError,RuntimeError,OSError,ValueError,zipfile.BadZipFile):
            notice('Unreadable checkpoint. Replaying '+case['id'][:7],warn=True)
def bundle(folder,rows):
    local=WORK/'results.zip'
    with zipfile.ZipFile(local,'w',zipfile.ZIP_DEFLATED) as z:
        for f in ('summary.json','comparison.csv','manifest.json'):
            if (folder/f).is_file():z.write(folder/f,f)
        for r in rows:
            label=r['id']
            z.write(folder/(label+'.json'),'cases/'+label+'.json')
            with zipfile.ZipFile(folder/(label+'.zip')) as part:
                for file in ('solver.log','loads.csv'):
                    z.writestr('cases/'+label+'-'+file,part.read(file))
        for pattern in ('*probe.log','compile.log','configure.log','active.log'):
            for f in WORK.glob(pattern):
                if f.is_file():z.write(f,'diagnostics/'+f.name)
    final=folder/'Osprey-Vela-report.zip'
    save(final,local.read_bytes())
    return final

def benchmark(plan,source):
    global _panel
    rows=[]
    selected=plan[:4] if TEST_SIZE=='four cases' else plan
    _panel=LiveProgress(selected,source,rows,name)
    try:
        return run_cases(plan,selected,source,rows,_panel)
    finally:
        _panel=None

def run_cases(plan,selected,source,rows,ui):
    first=plan[0]
    folder=ROOT/('setup-'+sha([name,driver,arch,plan])[:10])
    folder.mkdir(exist_ok=True)
    status='Interrupted'
    try:
        ui.show('Preparing the GPU solver')
        cap(BUILD_MINUTES)
        tick=time.monotonic()
        command,env,kind,buildhash=get_engine(first)
        setup_s=time.monotonic()-tick
        signature=dict(version=REV,solver='VelaCFD 0.9.0 FP64 CUDA',build=kind,sha256=buildhash,
                       gpu=name,arch=arch,driver=driver,plan=plan,blocks=[80,80])
        folder=ROOT/(re.sub('[^A-Za-z0-9]+','-',name)+'-'+sha(signature)[:12])
        folder.mkdir(exist_ok=True)
        write(folder/'manifest.json',dict(**signature,reference=source,setup_seconds=setup_s,test=TEST_SIZE,
            budget=dict(session_cu=SESSION_CU_LIMIT,cu_h=CU_PER_HOUR,minutes=BENCHMARK_MINUTES)))
        cap(BENCHMARK_MINUTES)
        if not ui.rich:print('Checkpoints',folder)
        status='Complete'
        for i,case in enumerate(selected,1):
            remaining()
            ui.begin(case)
            result=resume_row(folder,case)
            restored=result is not None
            if not restored:result=single(command,env,folder,case)
            rows.append(result)
            ui.finish_case(result,restored)
            if i==1 and not ui.rich:
                for line in dict.fromkeys(result['notices']):print(' ',line[:185])
            err=result['delta_pct_pct_Cm']
            report(folder,rows,'In progress')
            if np.any(abs(np.array(err))>[3.,3.,.01]) or result['local']>.001:
                status='Stopped · major discrepancy. Inspect solver.log'
                break
    except Limit as exc:status='Paused · '+str(exc)
    except KeyboardInterrupt:status='Stopped by user'
    except Exception as exc:
        status='Error · '+str(exc)[-1300:]
        raise
    finally:
        ui.show('Writing the report · '+status)
        info=report(folder,rows,status)
        final=bundle(folder,rows)
        ui.final=info
        ui.show(status)
        if not ui.rich:show(info)
        print('Report',final)
        print('Runtime still connected. Disconnect manually to stop charges.')
    return info
