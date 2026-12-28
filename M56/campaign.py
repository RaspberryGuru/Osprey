statefile=output/'search.json'
state=read(statefile,dict(best=ZERO,score=0.,rounds=[],pairs=[],lineages=[],pending=None,status='screening'))
def save():
    dump(statefile,state)
def good_base(r):
    if not r['ok']: raise Paused('HOLD · A07 reference failed. See case history and mesh log.')
def confirm(v):
    # Require matched comparisons. Do not silently claim grid independence.
    report={}
    for dt in [.0005,.00025]:
        t=[execute(spec(g,6,2,0,dt)) for g in [ZERO,v]]
        report[str(dt)]=[r.get('D') for r in t]
        if not all(r['ok'] for r in t):
            return dict(status='Transient HOLD',drag=report)
        if dt==.00025:
            for r,b in zip(t,last):
                if not grid_pass(b,r): return dict(status='Time-step HOLD',drag=report)
        last=t
    return dict(status='Transient screen complete' if (t[1]['D']<t[0]['D'] or TEST) else 'Transient ranking reversed',drag=report)
def grid_pass(a,b):
    return bool(a['ok'] and b['ok'] and abs(b['D']/a['D']-1)<.02 and
                abs(b['L']-a['L'])<.03*abs(a['L']) and abs(a['Cm']-b['Cm'])<.01)

def generation(p):
    print('Order',' → '.join(ACTIVE[i] for i in p['order']),flush=True)
    ref=execute(spec(ZERO))
    good_base(ref)
    rank=[]
    for task in p['tasks']:
        r=execute(spec(task['v']))
        if r['ok'] and task['v']!=state['best']: rank.append((loss(r,ref),task['v']))
    if not rank: raise Paused('HOLD · No usable screens')
    data=table()
    pairs=update_pairs(p,data)
    # Refit after observing centre-point CFD. Sweep one strong and one exploratory finalist.
    choices=[v for i,v in sorted(rank)]
    dm,sd=predictor(data)(choices,state['best'])
    explore=np.argsort(dm-.75*sd)
    shortlist=[choices[0]]
    for j in explore:
        if choices[j]!=shortlist[0]:
            shortlist.append(choices[j]);break
    bb=sweep(ZERO)
    for r in bb: good_base(r)
    finalists=[]
    for v in shortlist:
        rr=sweep(v)
        stats=assess(rr,bb)
        finalists.append(dict(v=v,coarse=stats))
    best=state['best']
    score=state['score']
    grid=False
    usable=[r for r in finalists if r['coarse']]
    for entry in sorted(usable,key=lambda r:-r['coarse']['score']):
        v=entry['v']
        if not TEST and entry['coarse']['score']<=0 and state['rounds']: continue
        entry['control']=controls(v,entry['coarse'])
        # Fine-grid feedback even if a stability/authority veto applies.
        finebase=sweep(ZERO,8)
        for r in finebase: good_base(r)
        fine=sweep(v,8)
        fine_stats=entry['fine']=assess(fine,finebase)
        if not fine_stats: continue
        match=all(grid_pass(a,b) for a,b in zip(sweep(v)+bb,fine+finebase))
        entry['absolute_grid_pass']=match
        diff=abs(entry['coarse']['gain']-fine_stats['gain'])
        entry['relative_grid_gap']=diff
        # Permit only a provisional search parent. Absolute mesh sign-off is separate.
        ok=entry['coarse']['eligible'] and fine_stats['eligible'] and entry['control']['ok']
        margin=max(.0005,.5*diff)
        if TEST or (ok and min(entry['coarse']['score'],fine_stats['score'])>score+margin and
                    min(entry['coarse']['gain'],fine_stats['gain'])>0):
            best,score=v,min(entry['coarse']['score'],fine_stats['score'])
            # A consistent paired saving permits diagnostic time stepping only.
            grid=match or diff<min(.005,.5*min(entry['coarse']['gain'],fine_stats['gain']))
            break
        if not TEST and entry['coarse']['score']<=0: break
    return dict(best=best,score=score,finalists=finalists,transient_candidate=grid,pairs=pairs,
                lineages=[v for v in choices if v!=best][:3])

def campaign():
    if state['status']=='screening':
        good_base(execute(spec(ZERO)))
        # Retain references for early detection of an invalid sweep.
        for r in sweep(ZERO): good_base(r)
    while state['status']=='screening':
        guard()
        if not state['pending']:
            p=plan(state,table())
            prev=state['rounds']
            if len(prev)>=5 and state['score']-(prev[-6]['score'] if len(prev)>5 else 0)<.005 and p['p_before']<.05:
                state['status']='plateau'
                state['p_next']=p['p_before']
                save();break
            state['pending']=p
            save()
        p=state['pending']
        print('Generation',len(state['rounds'])+1,'·',3*POOL,'proposals ·',heartbeat())
        result=generation(p)
        state['rounds'].append(dict(**p,**result))
        state['pairs'].extend(result['pairs'])
        state.update(best=result['best'],score=result['score'],pending=None,lineages=result['lineages'])
        if TEST: state['status']='fixture'
        save()
        publish('Generation saved')
        export_surface(state['best'])
    if state['status'] in ['plateau','fixture']:
        ready=any(r['transient_candidate'] and r['best']==state['best'] for r in state['rounds'])
        if TEST or (ready and TRANSIENT and state['best']!=ZERO):
            state['confirmation']=confirm(state['best'])
        else: state['confirmation']=dict(status='HOLD · no grid-qualified finalist or transient disabled')
        state['status']='Box pipeline complete' if TEST else 'Search plateau · screening only'
        save()
    return state['status']
