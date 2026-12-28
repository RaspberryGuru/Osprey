def fp64(d,step):
    for f in ['p','U','omega','k','nut']:
        with (d/str(step)/f).open('rb') as stream:
            raw=stream.read(1024)
        check(b'scalar=64' in raw and re.search(rb'format\s+binary;',raw),'Unverified double-precision field '+f)
def readloads(d,steps=160,offset=0):
    paths=list((d/'postProcessing/loads').glob('*/coefficient.dat'))
    check(len(paths)==1,'Expected one coefficient file per block')
    p=paths[0]
    header=next(l[1:].split() for l in p.read_text().splitlines() if l.startswith('# Time'))
    table=np.loadtxt(p,usecols=[header.index(k) for k in ['Time','Cd','Cl','CmPitch']],ndmin=2)
    check(table.shape==(steps,4) and np.isfinite(table).all() and np.array_equal(table[:,0],np.arange(1+offset,steps+offset+1)),
          'Missing or non-finite aerodynamic samples')
    table[:,1:3]*=.5*1.204*14**2*.405
    return table
def assess(case,history,txt):
    end=history[-20:,1:].mean(0)
    drift=abs(end-history[-40:-20,1:].mean(0))
    ref=np.array(case['ref'])
    diff=(end-ref)/np.r_[abs(ref[:2])/100,1.]
    loc=np.array(re.findall(r'sum local = ([^,]+)',txt),float)
    check(len(loc)>=160 and np.isfinite(loc).all(),'Continuity history missing or invalid')
    steady=bool(np.all(drift<np.r_[abs(end[:2])*.01,.002]) and abs(loc[-1])<1e-4)
    match=bool(np.all(abs(diff)<[.1,.1,.0001]))
    notices=[s for s in txt.splitlines() if 'VelaCFD notice [' in s and '[defaulted]' not in s]
    return dict(**case,mean=end.tolist(),delta_pct_pct_Cm=diff.tolist(),window=steady,match=match,
                local=float(loc[-1]),drift=drift.tolist(),notices=notices)
def compare(rows):
    indexed={(r['geometry'],r['n'],r['alpha'],r['e']):r for r in rows}
    checks=[]
    def test(label,gpu,cpu,tol,sign=False):
        passed=abs(gpu-cpu)<=tol and (not sign or np.sign(gpu)==np.sign(cpu))
        checks.append(dict(quantity=label,Vela=float(gpu),OpenFOAM=float(cpu),tolerance=tol,ok=bool(passed)))
    def values(g,n,a,e=0):
        r=indexed[g,n,a,e]
        return np.array([r['mean'],r['ref']])
    for n in (6,8):
        if not all((g,n,2,0) in indexed for g in ('candidate','A07')):continue
        pct=100*(1-values('candidate',n,2)[:,0]/values('A07',n,2)[:,0])
        test(f'N{n} 2° drag saving (%)',*pct,.1,True)
        drag={}
        for g in ('A07','candidate'):
            if not all((g,n,a,0) in indexed for a in (0,2,4)):continue
            curve=np.stack([values(g,n,a) for a in (0,2,4)],axis=1)
            slopes=(curve[:,2,2]-curve[:,0,2])/4
            test(f'N{n} {g} dCm/dα per deg',*slopes,5.e-5,True)
            if all(min(np.diff(L))>0 and L[0]<=37.33<=L[-1] for L in curve[:,:,1]):
                drag[g]=np.array([np.interp(37.33,r[:,1],r[:,0]) for r in curve])
            else:checks.append(dict(quantity=f'N{n} {g} lift bracket failed',ok=False))
        if len(drag)==2:
            test(f'N{n} drag saving at 37.33 N (%)',*(100*(1-drag['candidate']/drag['A07'])),.1,True)
    if all(('candidate',6,2,e) in indexed for e in (-4,4)):
        c=(values('candidate',6,2,4)-values('candidate',6,2,-4))/8
        test('N6 dCm/dδ per deg',*c[:,2],5.e-5,True)
        test('N6 dL/dδ N per deg',*c[:,1],.002,True)
    return checks

def summarize(rows):
    tests=compare(rows)
    n6=[r['wall_s'] for r in rows if r['n']==6]
    n8=[r['wall_s'] for r in rows if r['n']==8]
    perf={}
    if n6 and n8:
        # M5.6 generations 2 through 4. 31 N6 and 6 N8 completed per round.
        est=(31*np.mean(n6)+6*np.mean(n8))/60
        perf=dict(n6_s=np.mean(n6),n8_s=np.mean(n8),projected_case_minutes=est,
                  historical_minutes=187.8,estimated_speed_ratio=187.8/est)
    agreement=bool(rows) and all(r['match'] and r['window'] for r in rows) and all(c['ok'] for c in tests)
    if len(rows)<14:verdict='PRELIMINARY · full sweep pending' if agreement else 'HOLD · partial or discrepant'
    elif not agreement:verdict='HOLD · numerical disagreement'
    elif perf['estimated_speed_ratio']<4:verdict='HOLD · projected speed below 4×'
    else:verdict='REVIEW · replay and projected speed gates met'
    return dict(status=verdict,n_cases=len(rows),checks=tests,timing=perf,
                note='Relative to historical Colab case intervals, excluding one-time preparation. Review solver notices before adoption.')
def report(folder,rows,status):
    info=summarize(rows)
    info.update(run=status,session=clock_text())
    write(folder/'summary.json',info)
    cols=['id','geometry','n','alpha','e','D_N','L_N','Cm','ref_D_N','ref_L_N','ref_Cm','D_error_pct','L_error_pct','Cm_error',
          'window','match','local','wall_s','solver_s']
    f=io.StringIO()
    writer=csv.writer(f)
    writer.writerow(cols)
    for r in rows:writer.writerow([*[r[k] for k in cols[:5]],*r['mean'],*r['ref'],*r['delta_pct_pct_Cm'],
                                    *[r[k] for k in cols[-5:]]])
    save(folder/'comparison.csv',f.getvalue())
    return info
def show(info):
    print('\n'+info['run']+' · '+info['status'])
    for c in info['checks']:
        print('ok  ' if c['ok'] else 'HOLD',c['quantity'],
              ' Vela %.7f  OpenFOAM %.7f'%(c['Vela'],c['OpenFOAM']) if 'Vela' in c else '')
    t=info['timing']
    if t:print('Average wall time per case · N6 %.1f s · N8 %.1f s\nProjected 37 cases %.1f min vs 187.8 historical · %.2f×'%(t['n6_s'],t['n8_s'],t['projected_case_minutes'],t['estimated_speed_ratio']))
    print('Includes local case preparation, solver and case export. Excludes one-time setup. No evolution or automatic disconnect.')
