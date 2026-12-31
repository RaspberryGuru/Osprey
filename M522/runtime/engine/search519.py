"""Extra physical variation and diversity-biased sampling for M5.20.
Only the CFD ranker grades aircraft. Proposal priority never adds flight points.
"""
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
import math,random,json
import numpy as np
import pop517 as pop
import wing519 as wing
import structure519 as structure

from founders519 import experiment
import mix519 as mix
CLEAN,M01=experiment()
# Thirty-two deterministic lanes. Each joint experiment changes at least
# two active groups against the first donor after geometric normalization.
# These are distinct from the optional two-parent operator in every lane.
PODS=('ram-quad','split-pair','twin-scoops','ram-bare','fore-camera','recess','aft-quad','fore-pair','after-fairing')
JOINT={
    'wing-tail':('wing','stabilizer'), 'profile-mount':('wing','mount'),
    'tip-boom':('wing','mount'), 'saddle-wing':('saddle','wing'),
    'nacelle-wing':('mount','wing'),'rudder-tail':('vertical','stabilizer'),
    'bridge-tail':('bridge','stabilizer'), 'boom-bridge':('bridge','mount'),
    'nose-duct':('fuselage','duct'), 'split-camera':('camera','duct'),
    'vane-scoop':('vanes','duct'),'pod-bridge':('fuselage','bridge')}
DOMES={f'D{i:02d}-{shape}':shape for i,shape in enumerate(pop.POD_SHAPES[1:],1)}
MATCHED_IDS={'g001BASE','g001M01',*('g001'+role[:3] for role in DOMES)}
def tags(p):
    # Count expressed traits only, using bins that group near-identical variants.
    return tuple(str(k)+'='+str(x) for k,x in (
        ('span',int((p['span']-1300)//85)),('chord',int((p['chord']-225)//16)),('foil',p['foil']),
        ('sweep',round(p['sweep']/2)),('washout',round(p['twist'])),('tip',p['tip']//15),
        ('tailX',p['tailX']//40),('tailZ',p['tailZ']//20),('elev',round(p['elev']*20)),
        ('finShape',p['finShape']),('podShape',p['podShape']),('fin',p['fin']//17),('mount',p['arch']),('boom',p['boom']//25),
        ('pod',round(10*p['shape'])//3),('nose',round(10*p['nose'])),('rear',p['rearX']//15),
        ('camera',p['camX']//80),('recess',p['cam']>4),('duct',p['duct']),('fins',p['fins']),
        ('finX',p['finX']//120 if p['fins'] else '-'),
        ('inlet',p['inW']//6 if p['duct'] in ('nose','twin','scoop') else '-'),
        ('exit',p['outW']//6 if p['duct'] in ('nose','twin','scoop') else '-'),
        ('paired',p['duct']+'-'+str(p['fins']))))
def distribution(rows):return dict(Counter(t for row in rows for t in tags(row['p'])))
def rarity(traits,counts):
    return sum((1+counts.get(t,0))**-.5 for t in traits)/len(traits)
def recent(history):
    counts=Counter()
    for age,g in enumerate(history[-4:][::-1]):
        counts.update({t:v*(.7**age) for t,v in g.get('trait_counts',{}).items()})
    return counts

def breeders(rows,history,limit=12):
    """Four score leaders plus diverse mates. Keep rank and feasibility tiers intact."""
    from score517 import order
    ranked=[];seen=set()
    for r in sorted(rows,key=order):
        if r['key'] in seen:continue
        seen.add(r['key']);ranked.append(r)
    counts=recent(history)
    picked=[];audit=[];siblings=Counter()
    def take(row,role):
        ts=tags(row['p']);rare=rarity(ts,counts)
        audit.append(dict(id=row['id'],role=role,rarity=round(rare,5),eligible=row['eligible']))
        picked.append(row);counts.update({t:3 for t in ts});siblings.update(row.get('parents',[]))
    for r in ranked[:min(4,limit)]:take(r,'merit')
    traits={u['key']:set(tags(u['p'])) for u in ranked}
    indices={r['key']:j for j,r in enumerate(ranked)}
    while len(picked)<min(limit,len(ranked)):
        remaining=[u for u in ranked if u not in picked]
        def priority(r):
            sig=traits[r['key']]
            gap=min(len(sig-traits[v['key']])/len(sig) for v in picked)
            merit=1-indices[r['key']]/len(ranked)
            related=max([siblings[p] for p in r.get('parents',[])]+[0])
            utility=.36*merit+.34*gap+.30*rarity(sorted(sig),counts)-.055*min(3,related)
            # Under-resolved cases can't displace a guarded design. Within the
            # off-trim tier, large balance errors also reduce breeding priority.
            if not r['eligible']: utility-=.25*math.log1p(max(0.,r['deficit']))
            return (int(r['eligible']),utility)
        take(max(remaining,key=priority),'diversity')
    return picked,audit

def pod(role,rng):
    r=rng.randint; pick=rng.choice
    x=pick([r(-360,-234),r(-180,-40),r(-30,125)])
    c=dict(**pop.POD,podShape='legacy')
    c.update(camX=x,cam=r(1,6),tiltCam=r(21,48))
    if role=='recess':c.update(cam=r(6,12),camX=r(-145,110))
    if role=='fore-camera':c.update(camX=r(-365,-235),cam=r(1,6))
    if role=='after-fairing':c.update(duct='fair',camX=r(-195,133))
    if role in ('ram-quad','split-pair','twin-scoops','ram-bare'):
        c.update(duct={'split-pair':'twin','twin-scoops':'scoop'}.get(role,'nose'),
            inW=r(28,40),inH=r(16,22),inShape=pick(pop.SHAPES),boreW=r(27,38),boreH=r(12,15),
            boreShape=pick(pop.SHAPES),outW=r(25,36),outH=r(12,17),outShape=pick(pop.SHAPES),outDX=r(86,127))
        if role=='ram-quad':c.update(camX=r(-360,-220),inW=r(36,40),outW=r(31,36))
        if role=='split-pair':c.update(outW=r(18,26),outY=r(28,40),splitPct=r(55,76))
        if role=='twin-scoops':c.update(camX=r(-95,100),inW=r(24,27),boreW=r(20,22),outW=r(18,26),outY=r(29,39))
        if c['duct']!='scoop' and rng.random()<.18:
            c.update(route=pick(['line','manual']),aX=r(30,49),bX=r(68,90),aZ=r(-177,-150),bZ=r(-180,-158))
    if role in ('ram-quad','split-pair','aft-quad','fore-pair'):
        c.update(fins=4 if 'quad' in role else 2,finX=r(204,295),toe=r(-10,10),
                 finH=r(13,22),finL=r(65,100),finSweep=r(10,35))
        if role=='fore-pair':c.update(finX=r(-251,-67),camX=r(18,146))
    return c

def lane_names(g):
    first=('matched-base','manual-M01') if g==1 else ('recess','after-fairing')
    return (first+wing.FAMILIES+structure.GROUPS[0]+('ellipse','semi','aft-quad','fore-pair')
            +tuple(DOMES)+tuple(JOINT))

def kin(a,b):
    def pedigree(row):
        # The matched pod treatments share one airframe for ancestry purposes.
        return {('paired-001' if uid in MATCHED_IDS else uid)
                for uid in [row['id'],*row.get('parents',[])]}
    return bool(pedigree(a)&pedigree(b))

def active_block(p,name):
    values=mix.block(p,mix.GROUPS[name])
    if name=='wing' and p['foil']!='G4':values.pop('tipCamber')
    if name=='mount' and p['arch']!='A':values.pop('fillet')
    return values

def joint(role,a,b,rng,i):
    """Two specified groups must survive the changes. Preserve a complete
    donor component, using another group when both specified groups mutate."""
    def part(group):return mix.block(b,mix.GROUPS[group])
    def wingpart(f):return wing.wing(f,a,rng,i)
    def update(f,p=a):return structure.structure(f,p,rng,i)
    if role=='wing-tail':
        d={**part('stabilizer'),**wingpart(rng.choice(wing.FAMILIES[:3]))}
    elif role=='profile-mount':
        d={**part('mount'),**wingpart('airfoil')}
    elif role=='tip-boom':
        d={**part('mount'),**wingpart('wing-shape')}
    elif role=='saddle-wing':
        d={**part('wing'),**update('root-saddle')}
    elif role=='nacelle-wing':
        d={**part('wing'),**update('nacelle-junction')}
    elif role=='rudder-tail':
        d={**part('stabilizer'),**update('rudder-aspect'),'finShape':rng.choice(pop.FIN_SHAPES)}
    elif role=='bridge-tail':
        d={**part('stabilizer')}
        d.update(update('rear-bridge',{**a,**d}))
    elif role=='boom-bridge':
        d={**part('mount'),**update('boom-fairings')}
        # Let the mount bring its own boom location to keep it an intact block.
        d['boom']=b['boom']
    elif role=='nose-duct':
        d={**part('vertical'),**update('nose-sections'),**pod(rng.choice(('ram-quad','ram-bare')),rng)}
    elif role=='split-camera':
        d={**part('mount'),**pod('split-pair',rng)}
        if i%3==0:d.update(mix.block(pod('fore-camera',rng),mix.GROUPS['camera']))
    elif role=='vane-scoop':
        d={**part('wing'),**pod('twin-scoops',rng),
           **mix.block(pod('aft-quad',rng),mix.GROUPS['vanes'])}
        if i%2:d['fins']=2
    elif role=='pod-bridge':
        d={**part('bridge'),**update('pod-taper'),**pod(rng.choice(('recess','fore-camera','after-fairing')),rng)}
    else:raise ValueError('Unknown joint experiment '+role)
    p=pop.normalized({**a,**d})
    if any(active_block(a,k)==active_block(p,k) for k in JOINT[role]):return None
    return p

def make(role,idx,g,pool,rng,forms):
    if role in ('matched-base','manual-M01') and idx==0:
        return (CLEAN if role=='matched-base' else M01),[],('control' if role=='matched-base' else 'manual'),[role]
    if g==1 and role in DOMES and idx==0:
        return pop.normalized({**M01,'podShape':DOMES[role]}),[],'manual',[role]
    # A substantial immigrant pool is available even after elite convergence.
    base=rng.choice(pool) if pool and idx%5 not in (0,1) else None
    if role in ('fore-pair','aft-quad'):base=None
    a=base['p'] if base else mix.draw(rng,forms)
    parents=[base['id']] if base else []
    how='mutation' if base else 'immigrant'
    blocks=[role]
    partners=[r for r in pool if not kin(r,base)] if base else []
    mate=rng.choice(partners) if partners and (role in JOINT or rng.random()<.72) else None
    if mate:
        parents.append(mate['id']);how='crossover'
    if role in JOINT:
        b=mate['p'] if mate else mix.draw(rng,forms)
        p=joint(role,a,b,rng,idx)
        if p is None:return None
        blocks=list(JOINT[role])
    else:
        if mate:
            a,added=mix.combine(a,mate['p'],rng)
            blocks+=added
        if role in DOMES:
            # The reference cohort uses one common host. Further proposals
            # cross the frozen pod with other airframes and unchanged hardware.
            delta={'podShape':DOMES[role]}
        elif role in ('ellipse','semi'):
            delta={**structure.structure('rudder-aspect',a,rng,idx),'finShape':role}
        elif role in ('matched-base','manual-M01'):
            delta=pod('recess' if role=='matched-base' else 'after-fairing',rng)
        elif role in PODS:delta=pod(role,rng)
        elif role in wing.FAMILIES:delta=wing.wing(role,a,rng,idx)
        else:delta=structure.structure(role,a,rng,idx)
        p=pop.normalized({**a,**delta})
        if p==a and not mate:return None
    if mate:
        # Verify distinct active inheritance from each unrelated parent.
        def carries(x,y):
            return any(active_block(p,k)==active_block(x,k)!=active_block(y,k) for k in mix.GROUPS)
        pa,pb=base['p'],mate['p']
        if not (carries(pa,pb) and carries(pb,pa)):return None
    return p,parents,how,blocks

def top_up_joint(queue,valid,bad,evaluate,status):
    """Try unused joint reserves, in the frozen order, after normal coverage.
    The target is 12 usable screens. An exhausted pool remains visible."""
    done={r['id'] for r in valid+bad}
    needed=len(JOINT)-sum(r['family'] in JOINT for r in valid)
    for c in queue:
        if needed<=0:return
        if c['id'] in done or c['family'] not in JOINT:continue
        status(f"Joint replacement · {c['id']} · {needed} remaining")
        r=evaluate(c)
        (valid if r['valid'] else bad).append(r)
        done.add(c['id'])
        needed-=int(r['valid'])
    if needed>0:status(f'Joint screens below target by {needed} after reserves')

def propose(g,parents,seed,count=32,history=(),preflight=True,progress=None):
    if count!=32 or g<1:raise ValueError('M5.20 uses 32 scheduled designs per generation')
    forms=mix.library(seed,g,pod)
    names=lane_names(g)
    assert len(set(names))==count
    rng=random.Random(f'osprey520-{seed}-{g}')
    seen={pop.geometry_key(v['p']) for v in parents}|{pop.baseline()['key']}
    for past in history:
        seen.update(past.get('attempted_keys',[]))
        seen.update(r['key'] for r in past.get('ranking',[]))
    discarded=Counter();operators=Counter();families=Counter()
    recent_counts=recent(history)
    pool={}
    for slot,role in enumerate(names):
        lane=pool[role]=[]
        for i in range(256):
            proposal=make(role,i,g,parents,rng,forms)
            if proposal is None:discarded['unchanged']+=1;continue
            p,anc,how,blocks=proposal
            bad=pop._rough(p)
            if bad:discarded[bad]+=1;continue
            key=pop.geometry_key(p)
            if key in seen:discarded['duplicate']+=1;continue
            seen.add(key)
            cid=f'g{g:03d}x{slot*256+i:04d}'
            locked=how in ('control','manual')
            if locked:
                cid='g001'+role[:3] if role in DOMES else ('g001M01' if how=='manual' else 'g001BASE')
            family=role
            if g==1 and not locked and slot<2:family='recess' if not slot else 'after-fairing'
            item=dict(id=cid,key=key,p=p,parents=anc,family=family,blocks=blocks,operator=how,heuristic=pop.heuristic(p))
            lane.append((item,tags(p),np.asarray(pop.features(p)),rng.random()))
            operators[how]+=1;families[family]+=1
        if len(lane)<2:raise RuntimeError('Too few distinct proposals for '+role)
    selected=[];reserves=[];rejected=[];parent_counts=Counter()
    def chosen(lane,role,second):
        # Rank locally so that span/chord, profile and architecture extremes are
        # never all competing with the incumbent for the *same* CFD slot.
        X=np.stack([e[2] for e in lane])
        anchors=[pop.features(x['p']) for x in parents+selected+reserves]
        sep=np.min(np.linalg.norm(X[:,None,:]-np.asarray(anchors)[None,:,:],axis=2),axis=1) if anchors else np.ones(len(lane))
        def unit(x):
            x=np.asarray(x,dtype=float)
            return (x-x.min())/max(float(np.ptp(x)),1.e-9)
        rare=[rarity(t,recent_counts) for _,t,_,_ in lane]
        grade=unit([x[0]['heuristic'] for x in lane])
        priorities=.35*grade+.30*unit(rare)+.25*unit(sep)+.1*np.asarray([x[-1] for x in lane])
        fixed=0
        for j,(a,ts,_,_) in enumerate(lane):
            if a['operator'] in ('control','manual'):
                priorities[j]=100;fixed+=1
            if a['parents']:
                priorities[j]-=.075*max(parent_counts[s] for s in a['parents'])
            if a['operator']=='crossover' and role in JOINT:
                priorities[j]+=.55
        if g==1 and role in ('matched-base','manual-M01') and not second and fixed!=1:
            raise RuntimeError('Missing dedicated G001 experiment')
        tried=[]
        for j in np.argsort(-priorities):
            a=lane[j][0]
            if preflight:
                try:
                    with TemporaryDirectory() as tmp:pop.build(a,Path(tmp))
                except pop.InvalidGeometry as exc:
                    if priorities[j]>10 and role not in DOMES:raise
                    rejected.append(dict(id=a['id'],reason=str(exc),family=role))
                    tried.append(int(j));continue
            mix.annotate(a,forms,parents)
            a.update(strategy=('reserve' if second else 'scheduled')+' / '+role,
                     novelty=round(float(sep[j]),5),rarity=round(rare[j],5),
                     priority=round(float(priorities[j]),5))
            parent_counts.update(a['parents'])
            for t in lane[j][1]:recent_counts[t]+=2.
            for k in sorted(tried+[int(j)],reverse=True):lane.pop(k)
            return a
        raise RuntimeError('No candidate for '+role)
    for role in names:
        selected.append(chosen(pool[role],role,False))
        if progress and len(selected)%8==0:progress(f'G{g:03} · shortlisted {len(selected)}/{count} · checking fit')

    # Recheck shortlisted solids with the actual mesher before freezing
    # the slate. Only redraw the affected lane. A geometry that passes this
    # stage still has to pass volume mesh, passage and solver checks.
    if isinstance(preflight,dict):
        import mesh517,shutil
        from concurrent.futures import ThreadPoolExecutor
        def solid(a):
            try:
                with TemporaryDirectory() as tmp:
                    d=Path(tmp)
                    mass=pop.build(a,d)
                    shutil.copytree(mesh517.home/'base',d/'case')
                    surface=mesh517.checked_skin(d,preflight,json.loads((d/'model.json').read_text()))
                    a['skin_check']=dict(closed=True,mass_g=mass['g'],faces=surface['faces'],hash=surface['sha256'])
            except (mesh517.MeshReject,pop.InvalidGeometry) as e:
                return str(e)[:300]
        with ThreadPoolExecutor(max_workers=2) as workers:
            failures=[]
            for result in workers.map(solid,selected):
                failures.append(result)
                if progress and len(failures)%8==0:progress(f'G{g:03} · inspected {len(failures)}/{count} surfaces · {sum(bool(x) for x in failures)} to redraw')
        for j,(role,reason) in enumerate(zip(names,failures)):
            if reason and progress:progress(f'G{g:03} · checking alternate {role} crosses')
            for attempt in range(8):
                if not reason:break
                old=selected[j]
                if old['operator'] in ('control','manual') and role not in DOMES:
                    raise RuntimeError('Matched pair surface failed '+old['id']+' '+reason)
                rejected.append(dict(id=old['id'],reason=reason,family=role,stage='surface'))
                parent_counts.subtract(old['parents'])
                for t in tags(old['p']):recent_counts[t]-=2.
                selected[j]=chosen(pool[role],role,False)
                reason=solid(selected[j])
            if reason:
                selected[j]['skin_check']=dict(closed=False,reason=reason)
    for role in names:
        reserves.append(chosen(pool[role],role,True))
        if progress and len(reserves)%8==0:
            progress(f'G{g:03} · shortlisted {len(reserves)}/{count} reserves · checking fit')
    # Give early replacements to four-fin, combined and wing coverage.
    urgent=('aft-quad','nose-duct','short-wing','split-camera','airfoil','vane-scoop',
            'mid-wing','wing-tail','long-wing','rudder-tail','ellipse','saddle-wing','semi')
    reserves.sort(key=lambda a:urgent.index(a['family']) if a['family'] in urgent else len(urgent))
    for i,a in enumerate(selected+reserves,1):a['slot']=i
    stats=dict(proposals=256*len(names),unique=sum(families.values()),discarded=dict(discarded),
               operators=dict(operators),families=dict(families),reserve=len(reserves),
               selected=dict(Counter(a['family'] for a in selected)),preflight_rejections=rejected,
               scheduled_traits=distribution(selected),prior_traits=dict(recent(history)),
               pod_coverage={k:sum(k in pop.coverage(c) for c in selected) for k in ('camera','nose','fins','quad','mixed')})
    stats['lanes']=list(names)
    stats['joint_groups']={k:list(v) for k,v in JOINT.items()}
    stats['joint_scheduled']=sum(r['family'] in JOINT for r in selected)
    stats['joint_reserve']=sum(r['family'] in JOINT for r in reserves)
    stats['library_sizes']={k:len(v) for k,v in forms.items()}
    return dict(selected=selected,reserve=reserves,stats=stats,component_library=forms)
