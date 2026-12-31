"""Screening at 15 m/s, powered longitudinal balance. All dimensional loads include both halves.
Envelopes describe numerical variation only, not probabilistic error bars.
"""
from math import isfinite
import numpy as np

class Unbounded(ValueError): pass
FIELDS=('lift','drag','side','roll','pitch','yaw')
def summarize(trace,steps):
    t=np.asarray(trace,dtype=float)
    if t.shape!=(steps,7) or not np.array_equal(t[:,0],np.arange(1,steps+1)):
        raise RuntimeError(f'Expected one load record per solver iteration. Got {t.shape}.')
    if not np.isfinite(t).all(): raise Unbounded('Nonfinite load trace')
    n=min(80,steps//4)
    if n<20: raise ValueError('Too few steps for the window check')
    old=t[-2*n:-n,1:].mean(0)
    late=t[-n:,1:]
    mean=late.mean(0)
    drift=mean-old
    spread=np.ptp(late.reshape(4,-1,6).mean(1),axis=0)
    # Keep trend, block spread and conservative absolute floors.
    guard=np.maximum.reduce([abs(drift),spread*.5,np.array([.02,.005,.005,.002,.002,.002])])
    def kv(a):return dict(zip(FIELDS,map(float,a)))
    lift,drag,side,roll,pitch,yaw=mean
    if not (.02<drag<120 and -50<lift<300 and abs(side)<130 and max(abs(mean[3:]))<60):
        raise Unbounded('Outside broad airframe load bounds')
    if max(guard[0]/max(4,abs(lift)),guard[1]/max(1,drag))>.12 or max(guard[3:])>1.0:
        raise Unbounded('Last two force windows are unbounded')
    return dict(**kv(mean),guard=kv(guard),drift=kv(drift),spread=kv(spread),window=n,steps=steps)

def order(x):
    return (not x['eligible'], x['deficit'] if not x['eligible'] else 0., -x['score'],x['id'])
def choose(rows,limit=8):
    # At most two designs from one mutation family where alternatives exist.
    taken=[];seen=set();counts={}
    for cap in (2,limit):
        for row in sorted(rows,key=order):
            key=row['key'];f=row['family']
            if key in seen or counts.get(f,0)>=cap:continue
            seen.add(key);counts[f]=counts.get(f,0)+1
            taken.append(row)
            if len(taken)>=limit:return taken
    return taken
def plateau(history):
    """Operational stop after ten new rounds without a material advance."""
    if len(history)<11:return False
    a,b=history[-11],history[-1]
    return (a['eligible']==b['eligible'] and b['score']-a['score']<.5
            and all(h['fresh']>=h['minimum'] for h in history[-10:]))

import math
import score as rubric
START=[.8912093951908975,1.2745661374224084,4.392529686738976]
# Prior G025 local trim Jacobian. Used solely to propose a new direct solve.
J=np.array([[4.72927,.36645,1.18815],[.42096,.01594,-1.77396],[.011477,-.237016,-.021659]])
def balance(stats,op,mass,z):
    a,e,T=op
    w=mass['g']*.00980665
    qSc=.5*1.204*225.*mass['S']*mass['mac']*.001
    f=stats.copy()
    f['pitch']-=2*T*(z-.001*mass['cg'][2])
    f['lift']+=2*T*math.sin(math.radians(a))
    r=[f['lift']-w,f['drag']-2*T*math.cos(math.radians(a)),f['pitch']]
    g=[f['guard'][k] for k in ('lift','drag','pitch')]
    lim=[.005*w,.05,.001*qSc]
    ratios=(np.abs(r)+g)/lim
    return dict(**f,op=op,residual=r,limits=lim,weight=w,cm=f['pitch']/qSc,
                deficit=float(np.maximum(ratios-1,0).sum()),balanced=bool(max(ratios)<=1 and -2<=a<=2 and abs(e)<=6))
def advance(h):
    k=h[-1]
    jac=J.copy()
    for x,y in zip(h,h[1:]):
        d=np.subtract(y['op'],x['op'])
        if d@d>.001:
            jac+=np.outer(np.subtract(y['residual'],x['residual'])-jac@d,d)/(d@d)
    if np.linalg.cond(jac)>120:jac=J
    delta=np.linalg.solve(jac,-np.array(k['residual']))
    return np.clip(k['op']+delta.clip([-1.25,-2,-.8],[1.25,2,.8]),[-2,-6,2.7],[2,6,5.3]).tolist()
def pair(lo,hi,k,dx):
    return (hi[k]-lo[k])/dx,(lo['guard'][k]+hi['guard'][k])/dx
def rank(c,tests,mass,layout,watts,extended):
    center=tests['cruise']; a,e,T=center['op']; w=center['weight']
    eligible=center['balanced']
    flags=[]
    elev=ge=ma=gm=margin=sm_min=sm_max=None
    util=abs(e)/20
    auth=stab=0.
    if not eligible: flags.append('off trim')
    if 'e_low' in tests and 'e_high' in tests:
        low,high=tests['e_low'],tests['e_high']
        elev,ge=pair(low,high,'pitch',high['op'][1]-low['op'][1])
        if elev+ge<0 and all(sum(pair(l,h,'pitch',h['op'][1]-l['op'][1]))<0 for l,h in ((low,center),(center,high))):
            util=(abs(e)+(abs(center['pitch'])+center['guard']['pitch'])/(-elev-ge))/20
            auth=rubric.grade('authority',util/.30)
        else:flags.append('elevator unresolved or adverse')
    else:flags.append('elevator pair unavailable')
    if 'a_low' in tests and 'a_high' in tests:
        lo,hi=tests['a_low'],tests['a_high']
        ma,gm=pair(lo,hi,'pitch',1.5)
        def z(t):
            y=math.radians(t['op'][0])
            return (t['lift']*math.cos(y)+t['residual'][1]*math.sin(y),
                    t['guard']['lift']*math.cos(y)+t['guard']['drag']*abs(math.sin(y)))
        u,gu=z(lo);v,gv=z(hi)
        dz=(v-u)/1.5; gz=(gu+gv)/1.5; mac=mass['mac']*.001
        if dz>gz and mac>0:
            margin=-ma/(dz*mac)
            extremes=[-(ma+j*gm)/((dz+i*gz)*mac) for i in (-1,1) for j in (-1,1)]
            sm_min,sm_max=min(extremes),max(extremes)
            if sm_min>0:
                stab=rubric.grade('stability',max(abs(x-.10) for x in extremes)/.05)
            else:flags.append('pitch response unresolved or adverse')
        else:flags.append('normal force response unresolved')
    else:flags.append('pitch pair unavailable')
    if util>.30:flags.append('cruise travel')
    if not extended:flags.append('mesh concavity')
    lift_mark=60 if eligible else 0
    upper=rubric.grade('endurance',rubric.cruise_minutes(watts,0))
    energy=rubric.grade('endurance',rubric.cruise_minutes(watts,25)) if eligible else 0.
    if upper<60 and eligible:flags.append('endurance below target')
    if layout:
        make=rubric.layout_grade(layout['max_reach_mm'],layout['segments_per_side'],232.52884629591247,4)
    else:make=0.;flags.append('wing layout unavailable')
    indices=dict(support=.25*lift_mark,reserve=.15*auth,efficiency=.25*energy,
                 stability=.07*stab,manufacture=.03*make)
    grades=[rubric.mark('lift',60,'lower') if eligible else rubric.mark('lift',kind='open'),
            rubric.mark('endurance',upper,'upper') if eligible else rubric.mark('endurance',kind='open'),
            rubric.mark('print',make,'proxy') if layout else rubric.mark('print',kind='open')]
    grades.extend(rubric.mark(k,kind='open') for k in ('wind','gust','authority','stability'))
    report=rubric.assess(c['id'],grades,geometry=True,trim=eligible,numerics=True,panel='M519',confidence='screening only')
    return dict(**c,**indices,score=round(sum(indices.values()),6),status='TRIM' if eligible else 'OFF TRIM',
         eligible=eligible,flags=flags,alpha=a,command=e,T=T,weight=w,util=util,valid=True,
         power=watts,layout=layout,extended_ok=extended,cases=tests,stiffness=ma,stiffness_guard=gm,
         static_margin=margin,margin_bounds=[sm_min,sm_max],slope_Nm_deg=elev,slope_guard=ge,
         rubric=report,**{k:center[k] for k in ['lift','drag','pitch','cm','guard','residual','deficit']})
