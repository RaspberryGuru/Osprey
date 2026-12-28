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
        prepare(d,case,80)
        for n in (80,160):
            if n==160:
                ctl=d/'system/controlDict'
                ctl.write_text(ctl.read_text().replace('endTime 80;', 'endTime 160;'))
                (d/'postProcessing').rename(d/'first-block')
            tick=time.monotonic()
            txt=run_solver(command,env,d,log,key[:7]+' to '+str(n))
            elapsed+=time.monotonic()-tick
            logs.append(txt)
            fp64(d,n)
            histories.append(readloads(d,80,n-80))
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
            print('Unreadable checkpoint. Replaying',case['id'][:7])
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
    print('Report',final,flush=True)

def benchmark(plan,source):
    rows=[]
    first=plan[0]
    folder=ROOT/('setup-'+sha([name,driver,arch,plan])[:10])
    folder.mkdir(exist_ok=True)
    status='Interrupted'
    try:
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
        selected=plan[:4] if TEST_SIZE=='four cases' else plan
        print('Checkpoints',folder)
        status='Complete'
        for i,case in enumerate(selected,1):
            remaining()
            print(f"{i}/{len(selected)}  {case['id'][:7]}  {case['geometry']}  N{case['n']}  α {case['alpha']}°  δ {case['e']}° · {clock_text()}",flush=True)
            result=resume_row(folder,case)
            if result: print('Restored completed GPU case')
            else:result=single(command,env,folder,case)
            rows.append(result)
            d,l,m=result['mean']
            err=result['delta_pct_pct_Cm']
            print(f"  D {d:.5f} N · L {l:.5f} N · Cm {m:+.6f} · {result['wall_s']:.1f} s\n  ΔD {err[0]:+.4f}% · ΔL {err[1]:+.4f}% · ΔCm {err[2]:+.6f} ·",
                  'ok' if result['match'] and result['window'] else 'HOLD',flush=True)
            if i==1:
                for line in dict.fromkeys(result['notices']):print(' ',line[:185])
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
        print(clock_text(),'· Runtime stays connected. Disconnect manually to stop billing.')
        info=report(folder,rows,status)
        show(info)
        bundle(folder,rows)
    return info
