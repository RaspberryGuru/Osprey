GROUPS=['nose','root','rear','incidence','camber','twist','tip','spars','boom','tail','fin','pod','tilt nacelle','camera']
ACTIVE=GROUPS[:3]
POOL=12 if TEST else 2048
SEED=5607
ANGLES=[0,2,4]
WEIGHTS=np.array([.15,.7,.15])
@lru_cache(None)
def cached(path): return read(path)
def records():
    return [cached(p) for p in sorted(CACHE.glob('*.json'))]
def table():
    return {digest(r['spec']):r for r in records() if r['ok']}
def fetch(data,*args):
    return data.get(digest(spec(*args)))
def loss(r,b):
    # Dimensionless screening loss relative to A07 under matched conditions.
    q=min(r['tail_q']/max(b['tail_q'],1e-4),r['outer_q']/max(b['outer_q'],1e-4))
    return ((r['D']-b['D'])/max(abs(b['D']),.1)+.6*max(0,(b['L']-r['L'])/37.33)
            +.4*(abs(r['Cm'])-abs(b['Cm']))+.35*max(0,1-q))

def prior_loss(x):
    # Weak priors for reduced frontal width, smooth shoulder and low bridge thickness.
    return .0015*(x*x).sum(1)+.001*(x@np.array([-.55,1.,-.8,.25,.55,.9]))
def kernel(a,b,cuda=False):
    # Shared latent changes plus angle- and grid-specific discrepancy.
    if cuda:
        u,v=[torch.as_tensor(t,dtype=torch.float64,device='cuda') for t in (a,b)]
        d=torch.cdist(u[:,:6],v[:,:6])**2
        da=(u[:,6,None]-v[:,6])**2
        same=(u[:,7,None]==v[:,7]).double()
        return (torch.exp(-.5*d)*(0.50+.30*torch.exp(-.6*da)+.20*same)).cpu().numpy()
    from scipy.spatial.distance import cdist
    return np.exp(-.5*cdist(a[:,:6],b[:,:6],'sqeuclidean'))*(.50+.30*np.exp(-.6*(a[:,6,None]-b[:,6])**2)+.20*(a[:,7,None]==b[:,7]))

def predictor(data):
    X=[];Y=[];noise=[]
    for r in data.values():
        s=r['spec'];v=s['v']
        if s['dt']!=1 or s['e']: continue
        b=fetch(data,ZERO,s['n'],s['alpha'])
        if not b: continue
        X.append(v+[(s['alpha']-2)/2,s['n']])
        Y.append(loss(r,b))
        noise.append(max(.0004,(r['drift'][0]+b['drift'][0])/(2*max(abs(b['D']),.1))))
    x=np.array(X); sig=.006
    L=np.linalg.cholesky(kernel(x,x)+np.diag((np.array(noise)/sig)**2+1e-7))
    y=solve_triangular(L,np.asarray(Y)-prior_loss(x[:,:6]),lower=True)
    weights=WEIGHTS
    def features(a):
        global USE_GPU
        K=0
        for w,i in zip(weights,[-1.,0.,1.]):
            q=np.column_stack([a,np.full(len(a),i),np.full(len(a),8)])
            try: val=kernel(x,q,USE_GPU and len(a)>128)
            except RuntimeError as err:
                print('CUDA scoring unavailable. CPU fallback.',str(err)[:80]); USE_GPU=False; val=kernel(x,q)
            K=K+w*val
        return solve_triangular(L,K,lower=True)
    def predict(a,v):
        a=np.asarray(a)
        ref=np.array([v])
        phi=features(a)-features(ref)
        dm=prior_loss(a)-prior_loss(ref)[0]+y@phi
        k0=weights@(.70+.30*np.exp(-.6*np.subtract.outer([-1,0,1],[-1,0,1])**2))@weights
        var=2*k0*(1-np.exp(-.5*((a-ref)**2).sum(1)))-(phi*phi).sum(0)
        return dm,sig*np.sqrt(np.maximum(var,1e-10))
    return predict

def interactions(state,parent):
    # Locally weighted normal-normal updates for the absolute size of paired effects.
    prec=np.ones((3,3));acc=np.ones((3,3))*.001
    for row in state['pairs']:
        i,j=row['groups']
        wt=math.exp(-np.sum((np.array(parent)-row['origin'])**2)/2)/max(1,(row['noise']/.001)**2)
        for u,v in ((i,j),(j,i)):
            prec[u,v]+=wt
            acc[u,v]+=wt*abs(row['effect'])
    return acc/prec,.001/np.sqrt(prec)
def plan(state,data):
    gen=len(state['rounds'])
    rng=np.random.default_rng(SEED+gen)
    parent=state['best']
    predict=predictor(data)
    mu,std=interactions(state,parent)
    rates=np.array([1.,1.35,.58])
    order=[]
    while len(order)<3:
        p=rates.copy()
        if order: p*=1+(mu[order[-1]]+.5*std[order[-1]])/.001
        p[order]=0
        order.append(int(np.argmin(rng.exponential(size=3)/np.maximum(p,1e-12))))
    selected={}; tasks=[];prob=0.
    for i in order:
        pool=np.tile(parent,(POOL,1))
        h=slice(2*i,2*i+2)
        a=pool[:,h]+rng.normal(0,max(.18,.6*.88**gen),(POOL,2))
        # Reflection avoids duplicates at the bounds. Include global proposals.
        a=1-abs((a+1)%4-2)
        a[:POOL//4]=rng.uniform(-1,1,(POOL//4,2))
        pool[:,h]=a
        dm,sd=predict(pool,parent)
        prob=max(prob,float(ndtr((-.005-dm)/sd).max()))
        idx=np.argsort(dm-.35*sd)
        inds=[*idx[:2],*idx[POOL//2-1:POOL//2+1],*idx[-2:]]
        selected[i]=pool[inds].tolist()
        for k,j in enumerate(inds):
            tasks.append(dict(group=ACTIVE[i],rank=['top','middle','bottom'][k//2],v=pool[j].tolist(),mu=dm[j],sd=sd[j]))
    combos=[]
    for i,j in zip(order,order[1:]+order[:1]):
        a,b=selected[i][0],selected[j][0]
        ab=a.copy();ab[j*2:j*2+2]=b[j*2:j*2+2]
        combos.append(dict(groups=[i,j],a=a,b=b,v=ab))
    # Preserve runner-up lineages. Evaluate recombination as a whole aircraft.
    if state['lineages']:
        child=state['lineages'][0].copy()
        i=order[0];child[2*i:2*i+2]=selected[i][1][2*i:2*i+2]
        tasks.append(dict(group='crossover',rank='challenger',v=child))
    novel=rng.uniform(-1,1,6).tolist()
    tasks.append(dict(group='global',rank='novel',v=novel))
    # Evaluate the conditional pair as soon as both singletons are known.
    c=combos[0]
    tasks.insert(12,dict(group='paired',rank='factorial',v=c['v']))
    for c in combos[1:]: tasks.append(dict(group='paired',rank='factorial',v=c['v']))
    return dict(order=order,origin=parent,coupling=mu,uncertainty=std,tasks=tasks,combos=combos,p_before=prob)

def update_pairs(plan,data):
    rows=[]
    base=fetch(data,ZERO)
    for pair in plan['combos']:
        rr=[fetch(data,v) for v in [plan['origin'],pair['a'],pair['b'],pair['v']]]
        if not all(rr): continue
        signed=np.array([1,-1,-1,1])
        delta=signed@np.array([loss(r,base) for r in rr])
        rows.append(dict(origin=plan['origin'],groups=pair['groups'],effect=delta,
                         drag_N=signed@np.array([r['D'] for r in rr]),noise=sum(r['drift'][0] for r in rr)/base['D']))
    return rows

def sweep(v,n=6):
    return [execute(spec(v,n,a)) for a in ANGLES]
def assess(rr,bb):
    if not all(r['ok'] for r in rr+bb): return None
    def cruise(rows):
        L=np.array([r['L'] for r in rows])
        target=37.33 if not TEST else bb[1]['L']
        if not TEST and (min(np.diff(L))<=0 or not L[0]<=target<=L[-1]): return None
        return [float(np.interp(target,L,y)) for y in [[r['D'] for r in rows],ANGLES,[r['Cm'] for r in rows]]]
    a,b=cruise(rr),cruise(bb)
    if not a or not b: return None
    q=min(r[k]/max(ref[k],1e-4) for r,ref in zip(rr,bb) for k in ['tail_q','outer_q'])
    slope=(rr[-1]['Cm']-rr[0]['Cm'])/4
    gain=(b[0]-a[0])/b[0]
    score=.65*gain-.35*sum(w*loss(r,ref) for w,r,ref in zip(WEIGHTS,rr,bb))
    return dict(score=score,gain=gain,W_aero=14*a[0],angle=a[1],Cm=a[2],Cm_per_deg=slope,min_q=q,
                eligible=TEST or (q>=.95 and slope<0 and abs(a[2])<=.03 and .5<=a[1]<=2.5))

def controls(v,summary):
    plus,minus=[execute(spec(v,6,2,i)) for i in [4,-4]]
    if not plus['ok'] or not minus['ok']: return dict(ok=False)
    slope=(plus['Cm']-minus['Cm'])/8
    util=abs(summary['Cm'])/(max(abs(slope),1.e-8)*20)
    return dict(ok=TEST or (util<=.60 and slope<0),trim_travel_fraction=util,dCm_per_deg=slope,
                peak_probe_hinge_Nm=max(plus['hinge_Nm'],minus['hinge_Nm']))
