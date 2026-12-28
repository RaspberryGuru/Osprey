CACHE=output/'cases'
CACHE.mkdir(exist_ok=True)
ZERO=[0.]*6
def spec(v,n=6,alpha=2,e=0,dt=1):
    return dict(version=1,mode=MODE,v=list(map(float,v)),n=n,alpha=alpha,e=e,dt=dt,
                steps=(12 if dt==1 else 8) if TEST else (160 if dt==1 else round(1/dt)))
def filename(s):
    return CACHE/(digest(s)+'.json')
def execute(s):
    path=filename(s)
    if path.exists():
        record=cached(path)
        ensure(record['spec']==s,'Cache key mismatch')
        return record
    guard()
    v,n,alpha,e,dt=[s[k] for k in ['v','n','alpha','e','dt']]
    print(f"{path.stem[:7]} N{n}  α {alpha}°  δ {e}°  dt {dt}  {heartbeat()}",flush=True)
    dump(output/'active.json',s)
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        d=Path(tmp)/'mesh'
        shutil.copytree(template(n),d)
        if not shape(d,v,e):
            shutil.copyfile(output/'last-mesh.log',path.with_suffix('.log'))
            result=dict(spec=s,ok=False,issue='checkMesh failed')
        else:
            try:
                result=solve(d,s)
            except NumericalFailure as err:
                shutil.copyfile(d/'latest.log',path.with_suffix('.log'))
                result=dict(spec=s,ok=False,issue=str(err))
    dump(path,result)
    if 'D' in result: print('  D %.5f N  L %.5f N  Cm %+.6f   '%(result['D'],result['L'],result['Cm']),result['issue'] or 'ok',flush=True)
    else: print(result['issue'])
    heartbeat()
    if 'publish' in globals(): publish('Running')
    return result

def solve(d,s):
    alpha,dt,total=s['alpha'],s['dt'],s['steps']
    transient=dt<1
    t=np.radians(alpha)
    c,h=math.cos(t),math.sin(t)
    u=d/'0/U'
    u.write_text(re.sub(r'uniform \([^)]+\)',f'uniform ({14*c} 0 {14*h})',u.read_text()))
    cfg=(d/'system/controlDict').read_text()
    cfg=re.sub(r'dragDir \([^)]+\)',f'dragDir ({c} 0 {h})',cfg)
    cfg=re.sub(r'liftDir \([^)]+\)',f'liftDir ({-h} 0 {c})',cfg)
    def steps(key,ident,text,block):
        tau=ident['dt']
        m=restore(d,key,ident)
        a=len(m['history'])
        while a<ident['steps'] and not (tau<1 and m['maxCo']>1):
            b=min(a+block,ident['steps'])
            data,m['local'],peak,end=segment(d,'simpleFoam' if tau==1 else 'pimpleFoam',a,b,tau,text,key)
            m['history'].extend(data)
            m['maxCo']=max(peak,m['maxCo'])
            log=(d/'latest.log').read_text()
            split=re.findall(r'\bCd\s*:\s*\S+\s+\(pressure:\s*(\S+)\s+viscous:\s*([^)]+)\)',log)
            if split: m['last_split']=(np.array(split[-1],float)*SCALE).tolist()
            checkpoint(d,key,m,end)
            a=b
            heartbeat()
            if not TEST: print('  Saved',a,'/',ident['steps'],flush=True)
        return m
    if transient:
        steady=spec(s['v'],s['n'],alpha,s['e'])
        base_run=steps('seed',steady,cfg,6 if TEST else 80)
        if (d/'postProcessing').exists(): shutil.rmtree(d/'postProcessing')
        for field in FIELDS: shutil.copyfile(d/str(steady['steps'])/field,d/'0'/field)
        for sub in list(d.iterdir()):
            if sub.name.isdigit() and int(sub.name): shutil.rmtree(sub)
        for filename in ['fvSolution','fvSchemes']: shutil.copyfile(d/'transientSettings'/filename,d/'system'/filename)
        cfg=cfg.replace('simpleFoam','pimpleFoam')+'\ntimePrecision 10;\n'
    m=steps('time' if transient else 'steady',s,cfg,(4 if transient else 6) if TEST else (100 if transient else 80))
    hist=np.asarray(m['history'])
    np.savetxt(CACHE/(digest(s)+'.csv'),hist,header='step_or_s,D_N,L_N,Cm',comments='',delimiter=',')
    if m['maxCo']>1: return dict(spec=s,ok=False,issue='peak Courant above one',peak=m['maxCo'])
    ensure(len(hist)==total and np.allclose(hist[:,0],np.arange(1,total+1)*dt,atol=1e-9,rtol=0),'Restart mismatch')
    w=hist[-(8 if TEST else (round(.4/dt) if transient else 40)):,1:]
    a,b=np.split(w,2)
    mean=w.mean(0) if transient else b.mean(0)
    err=abs(a.mean(0)-b.mean(0))
    ok=bool(np.all(err<np.r_[abs(mean[:2])*.01,.002]) and abs(m['local'])<1e-4 and mean[0]>0)
    if transient:
        phase=w[1::2]-w[::2]
        ok=ok and bool(np.all(abs(phase.mean(0))<np.r_[abs(mean[:2])*.02,.004]) and
                       np.all(np.sqrt(np.mean(phase**2,0))<np.r_[abs(mean[:2])*.2,.05]))
    if not TEST and s['v']==ZERO and alpha==2 and not s['e'] and not transient:
        ref=REF['curve' if s['n']==6 else 'curve'+str(s['n'])]['mean']
        ok=ok and bool(np.all(abs(mean-ref)<np.r_[np.abs(ref[:2])*.005,.002]))
    info=metrics(d,format(total*dt,'.10g'),alpha)
    if 'last_split' not in m and not TEST: ok=False
    if 'last_split' in m:
        info.update(pdrag=m['last_split'][0],viscous=m['last_split'][1])
        if not TEST: ok=ok and abs(info['pressure_last_N']-info['pdrag'])<.01
    return dict(spec=s,ok=ok or TEST,issue=('fixture only' if TEST else ('' if ok else 'window, force or replay failed')),
                window=ok,D=mean[0],L=mean[1],Cm=mean[2],peak=m['maxCo'],local=m['local'],drift=err.tolist(),**info)
