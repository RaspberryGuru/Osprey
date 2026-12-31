"""M5.20 population search. Heuristics allocate CFD slots only.

All lengths mm unless noted. The atmosphere, payload and battery station
remain fixed. Geometry and mass are rebuilt from the exact selected vector.
"""
from pathlib import Path
from collections import Counter, defaultdict
import hashlib
import json
import math
import random
import subprocess
import numpy as np
from clearance517 import audit
HERE=Path(__file__).resolve().parent
BASE=json.loads((HERE/'g025.json').read_text())['p']
DRIVE=dict(prop=12,blades=2,rearProp=11,rearBlades=3)
POD=dict(camX=74,cam=0,tiltCam=0,finX=230,fins=0,toe=6,finH=16,finL=74,finSweep=25,
    duct='off',inW=32,inH=20,inShape='oval',boreW=32,boreH=14,boreShape='soft',
    outW=30,outH=14,outShape='soft',outDX=100,outY=32,splitPct=66,route='arc',
    aX=40,bX=83,aZ=-165,bZ=-171,aY=0,bY=0)
POD_SHAPES=('legacy','dome','compact','cheeks','split','ramp','sealed')
FIN_SHAPES=('stock','ellipse','semi')
BASE.update(**DRIVE,**POD,podShape='legacy',finShape='stock')
class InvalidGeometry(ValueError):
    """A candidate-specific geometric rejection. Do not swallow setup errors."""

def baseline():
    p={**BASE,'v':list(BASE['v'])}
    return dict(id='G025',p=p,family='reference',parents=[],heuristic=heuristic(p),key=geometry_key(p))

def panel_design(cid='combined',**overrides):
    """One parameterized test article relative to the G025 powered control."""
    p=normalized(overrides)
    blocks=[f for f in POD_FAMILIES if any(p[k]!=POD[k] for k in FAMILIES[f])]
    return dict(id=cid,p=p,family=blocks[0] if blocks else 'reference',parents=['G025'],
                heuristic=heuristic(p),key=geometry_key(p),operator='immigrant',blocks=blocks)

def coverage(c):
    """Distinct design obligations. A paired outlet also draws from the nose."""
    p=c['p']
    roles=[]
    if p['camX']!=POD['camX']:roles.append('camera')
    if p['duct'] in ('nose','twin'):roles.append('nose')
    if p['fins'] and c.get('operator')=='immigrant':roles.append('fins')
    if p['fins']==4:roles.append('quad')
    if p['fins'] and p['duct'] in ('nose','twin','scoop'):roles.append('mixed')
    if p.get('finShape','stock')!='stock':roles.append(p['finShape'])
    if p.get('podShape','legacy')!='legacy':roles.append('dome-pod')
    from search519 import JOINT
    if c.get('family') in JOINT:roles.append('joint')
    if p['foil']!='G4':roles.append('airfoil')
    if p['span']<=1460:roles.append('short')
    if 1470<=p['span']<=1630:roles.append('mid')
    if p['span']>=1650:roles.append('long')
    return roles

def geometry_key(p):
    # Blade dimensions, materials, and payload choices do not distinguish
    # surface CFD jobs with the drive held fixed. The mass model still sees all attributes.
    p=normalized(p)
    g={k:v for k,v in p.items() if k not in {'prop','rearProp','blades','rearBlades','foam','skin','infill','battery','fpga','packX'}}
    if p['foil']!='G4':g.pop('tipCamber',None)
    if p['arch']!='A':g.pop('fillet',None)
    # A candidate serialized through Node can round 260.0 to 260. Match both.
    g={k:[float(i) for i in x] if isinstance(x,list) else float(x) if isinstance(x,(float,int)) else x for k,x in g.items()}
    return hashlib.sha256(json.dumps(g,sort_keys=True,allow_nan=False,separators=(',',':')).encode()).hexdigest()[:20]

def normalized(q):
    p={**BASE,**q,**DRIVE}
    p['v']=list(p['v'])
    if p['arch']!='A':p['station']=p['boom']
    if p['arch']=='B':p['pivotZ']=-78
    # Canonical inactive settings prevent novelty or parent credit for hidden changes.
    if not p['fins']:
        for k in FAMILIES['belly-fins']:p[k]=POD[k]
    if p['duct'] in ('off','fair'):
        for k in FAMILIES['ducts']:
            if k!='duct':p[k]=POD[k]
    if p['duct']!='twin':p['splitPct']=POD['splitPct']
    if p['duct'] not in ('twin','scoop'):p['outY']=POD['outY']
    if p['duct']=='scoop':p['route']=POD['route']
    if p['route']!='manual':
        for k in ('aX','bX','aZ','bZ'):p[k]=POD[k]
    if p['aY'] or p['bY']:raise InvalidGeometry('The cruise half-mesh requires symmetric routing')
    if p['finShape'] not in FIN_SHAPES or p['podShape'] not in POD_SHAPES:
        raise InvalidGeometry('Unknown fin or pod treatment')
    if p['podShape']!='legacy':
        from pods520 import normalize_pod
        normalize_pod(p)
    return p

def _internal_gap(hull,paths,exit_x):
    """Minimum vertical/side margin before the through-duct outlet collar (mm).

    Probe every perimeter point, including hull and passage breakpoints and
    midpoints. This is a conservative sample screen, not a watertightness test.
    """
    hs=np.asarray(hull['sections'],float)
    hx=hs[:,0,0]
    if np.any(np.diff(hx)<=0):raise InvalidGeometry('Nonmonotone nose stations')
    n=hs.shape[1]//2
    last=exit_x-50
    gap=math.inf
    for part in paths:
        rings=np.asarray(part['sections'],float)
        xs=rings[:,0,0]
        if np.any(np.diff(xs)<=0):raise InvalidGeometry('Nonmonotone passage stations')
        if xs[0]>=last:continue
        sample=np.unique(np.r_[xs,hx[(hx>xs[0])&(hx<xs[-1])],(xs[:-1]+xs[1:])/2,min(xs[-1],last)])
        def at(x,locations,array):
            j=min(len(locations)-2,max(0,np.searchsorted(locations,x)-1))
            f=(x-locations[j])/(locations[j+1]-locations[j])
            return array[j]+f*(array[j+1]-array[j])
        for x in sample[sample<=last]:
            skin=at(x,hx,hs)
            y,z=at(x,xs,rings)[:,1:].T
            lower=skin[np.arange(n,2*n+1)%(2*n)]
            upper=skin[n::-1]
            gap=min(gap,y.min()-skin[n,1],skin[0,1]-y.max(),
                    np.min(z-np.interp(y,*lower[:,1:].T)),np.min(np.interp(y,*upper[:,1:].T)-z))
    if not math.isfinite(gap):raise InvalidGeometry('Missing internal passage')
    return float(gap)

def pod_audit(model):
    """Reject physical interference, retain sight and skid footprint advisories."""
    p=model['p'];parts=model['parts'];b=model['belly'];d=b['ductInfo']
    flags=[]
    for part in parts:
        for k in ('sections','inner','rotation','size','c','a','b','r'):
            if k in part and not np.isfinite(np.asarray(part[k],dtype=float)).all():
                raise InvalidGeometry('Nonfinite '+part['name']+' '+k)
    for k,v in [('packGap',2),('sweep',10)]:
        if b[k] is None or not math.isfinite(b[k]) or b[k]<v:flags.append('Camera '+k)
    if sum(q['group']=='fins' for q in parts)!=p['fins']:flags.append('Missing or excess vanes')
    flags.extend(x for x in b['warnings'] if x.startswith('Belly fins '))
    for k in ('camGap','fairGap','gearGap'):
        if b.get(k) is not None and b[k]<1:flags.append('Vane '+k)
    if p.get('podShape','legacy')!='legacy':
        from pods520 import inspect
        gaps=inspect(model,flags)
        return dict(flags=flags,warnings=b['warnings'],packGap=b['packGap'],sweep=b['sweep'],
                    module=p['podShape'],clearances_mm=gaps,metrics=b['metrics'])
    skin_gap=None
    if p['duct'] in ('scoop','nose','twin'):
        if len(d['paths'])!={'nose':1,'twin':3,'scoop':2}[p['duct']]:flags.append('Duct path count')
        for k in ('minGap','yokeGap'):
            if d.get(k) is None or not math.isfinite(d[k]) or d[k]<1.5:flags.append('Duct '+k)
        flags.extend('Duct '+k for k in ('issues','constrained','overhang','splitOverlap','below') if d[k])
        if p['duct']!='scoop':
            hull=next(q for q in parts if q['group']=='hull')
            paths=[q for q in parts if q['name']=='Nose_Plenum' or q['name'].endswith('_Bypass')]
            skin_gap=_internal_gap(hull,paths,d['exitX'])
            if skin_gap<=0:flags.append('Early passage breakthrough')
    return dict(flags=flags,warnings=b['warnings'],packGap=b['packGap'],sweep=b['sweep'],
                internal_skin_gap_mm=skin_gap,metrics=b['metrics'])

def build(candidate,root):
    root=Path(root)
    root.mkdir(parents=True,exist_ok=True)
    msg={'p':normalized(candidate['p']),'id':candidate['id']}
    data=subprocess.check_output(['node',str(HERE/'render517.js')],cwd=HERE,
        input=json.dumps(msg,allow_nan=False).encode())
    record=json.loads(data)
    model,mass=record['model'],record['mass']
    if model['p']!=msg['p'] or not mass['g'] or not math.isfinite(mass['g']) or mass['g']<=0 or not np.isfinite(np.array(mass['cg'],float)).all():
        raise InvalidGeometry('Invalid parameter round trip or mass')
    pod=pod_audit(model)
    (root/'model.json').write_text(json.dumps(model,separators=(',',':'),allow_nan=False))
    (root/'mass.json').write_text(json.dumps(mass,indent=2,allow_nan=False))
    fit=model['sparFit']
    if not fit['ok']:raise InvalidGeometry('Spars: '+fit['reason'])
    report=audit(model,plan=False)
    report['fit']=fit
    report['pod']=pod
    if pod['flags']:
        report['flags'].extend(pod['flags'])
        report['status']='HOLD'
    (root/'screen.json').write_text(json.dumps(report,separators=(',',':'),allow_nan=False))
    if report['status']!='PASS':
        raise InvalidGeometry(', '.join(report['flags']))
    return mass

def heuristic(p):
    # Low-cost finite-wing estimate at 15 m/s, 2 degrees of body incidence.
    # G4 offset anchored to the M5.16 cruise lift, other sections use
    # camber-based shifts. These proxies never enter the CFD ranking.
    area=p['span']*p['chord']*(1+p['taper'])*.5e-6
    ar=(p['span']*.001)**2/area
    angle=2+p['inc']-.45*p['twist']+{'G4':1.95,'4412':2.35,'4415':2.35,'2412':1.2,'2415':1.2,'0012':0}[p['foil']]
    cl=2*math.pi*math.radians(angle)*math.cos(math.radians(p['sweep']))/(1+2/(.82*ar))
    w=40.17+9*(area-.405)+.005*(p['tailX']-787)+.003*(p['boom']-395)
    lift=135.45*area*cl
    drag=135.45*(.024*area+area*cl*cl/(math.pi*.8*ar)+.044*p['width']*p['height']+.0015*p['nacelle']**2)
    reserve=(p['tailX']-88)/699*(p['boom']/395)*(p['tailChord']/100)*(p['elev']/.26)**.65
    score=.56*math.exp(-abs(lift/w-1.04)*3)+.24*min(1.,reserve/1.15)+.20*min(1.,max(0.,lift/drag/5))
    return round(100*score,6)

# (lower, upper, grid increment). Fixed fields stay at the G025 values.
BOUNDS=dict(span=(1300,1800,5),chord=(225,320,1),taper=(.65,.92,.005),
    inc=(4.5,7.25,.05),twist=(0,3,.05),sweep=(-3,6,.1),dihedral=(0,.8,.05),
    tip=(10,65,1),tipCamber=(.72,1.22,.01),nose=(.82,1.23,.005),
    shape=(2.55,3.4,.01),width=(.99,1.065,.005),height=(.995,1.065,.005),
    after=(.85,1.13,.005),blend=(235,330,2),wingZ=(-63,-55,.5),crown=(0,6,.5),
    tailX=(750,900,2),tailZ=(-78,-24,1),tailInc=(.25,5,.05),
    tailChord=(85,125,1),elev=(.20,.34,.005),fin=(120,185,1),rudder=(26,40,1),
    boom=(340,435,1),boomFair=(0,.95,.05),beamFair=(.65,1.35,.01),
    station=(335,500,1),pivotX=(-160,-110,1),pivotZ=(-46,-26,1),
    nacelle=(.84,1.14,.01),fillet=(.9,1.22,.01),local=(0,4,.25),
    rearX=(505,570,1),rearZ=(-36,-12,1),prop=(7,12,1),rearProp=(7,12,1),
    camX=(-365,175,1),cam=(0,12,1),tiltCam=(0,50,1),
    finX=(-255,295,1),toe=(-10,10,1),finH=(13,22,1),finL=(65,100,1),finSweep=(10,35,1),
    inW=(24,40,1),inH=(16,22,1),boreW=(20,38,1),boreH=(12,16,1),
    outW=(18,36,1),outH=(12,18,1),outDX=(84,128,1),outY=(26,42,1),splitPct=(55,76,1),
    aX=(30,49,1),bX=(68,90,1),aZ=(-177,-150,1),bZ=(-180,-158,1),
    **{'v'+str(i):(-1,1,.01) for i in range(6)})
SHAPES=('oval','soft','rect')
CHOICES=dict(finShape=FIN_SHAPES,podShape=POD_SHAPES,arch=('A','B','C'),foil=('G4','2412','4412','0012','2415','4415'),
             duct=('off','nose','twin','scoop','fair'),route=('arc','line','manual'),
             fins=(0,2,4),inShape=SHAPES,boreShape=SHAPES,outShape=SHAPES,
             blades=(2,3),rearBlades=(2,3))
# Each family is an editable geometric block. Use joint mutations for strongly
# coupled parameters and transfer complete blocks in recombination.
FAMILIES={
 'span':('span',),'planform':('chord','taper'),'profile':('foil','inc'),
 'twist':('twist','inc'),'wingtip':('tip','tipCamber'),
 'sweep':('sweep','dihedral'),'root':('blend','v2','v3'),
 'lid':('wingZ','crown'),'nose':('nose','v0','v1'),
 'pod':('width','height','shape'),'afterbody':('after','shape'),
 'tail-arm':('tailX','tailZ'),'elevator':('tailChord','elev','tailInc'),
 'fin':('fin','rudder','finShape'),'booms':('boom','boomFair'),
 'bridge':('rearX','rearZ','v4','v5','beamFair'),
 'mount':('arch','station','pivotX','pivotZ','boom'),
 'nacelle':('nacelle','fillet','local'),
 'front-drive':('prop','blades','pivotX','nacelle'),
 'rear-drive':('rearProp','rearBlades','rearX','rearZ'),
 'incidence':('inc',),'tail-angle':('tailInc',),
 'camera':('camX','cam','tiltCam'),
 'ducts':('duct','inW','inH','inShape','boreW','boreH','boreShape','outW','outH',
          'outShape','outDX','outY','splitPct','route','aX','bX','aZ','bZ'),
 'belly-fins':('fins','finX','toe','finH','finL','finSweep'),
}
POD_FAMILIES=('camera','ducts','belly-fins')
NAMES=tuple(FAMILIES)
def flat(p):
    q=normalized(p)
    vals=q.pop('v')
    return {**q,**{'v'+str(i):v for i,v in enumerate(vals)}}
def fromflat(q):
    d=dict(q)
    d['v']=[d.pop('v'+str(i)) for i in range(6)]
    return normalized(d)
def mutate(q,names,rng,scale):
    for name in names:
        genes=FAMILIES[name]
        # Keep active ducts at their current topology for most small changes.
        # Without this, every local proposal would also reset the routing.
        if name in POD_FAMILIES and scale<1:
            gates={'ducts':'duct','belly-fins':'fins'}
            gate=gates.get(name)
            if gate and q[gate]==POD[gate]:
                q[gate]=rng.choice(CHOICES[gate][1:])
            active=[g for g in genes if g!=gate or rng.random()<.15]
            genes=rng.sample(active,min(len(active),rng.randint(1,3)))
        for gene in genes:
            if gene in CHOICES:
                if scale>=1 or name in POD_FAMILIES or rng.random()<.7:
                    q[gene]=rng.choice([x for x in CHOICES[gene] if x!=q[gene]])
                continue
            a,b,dx=BOUNDS[gene]
            old=q[gene] if q[gene] is not None else q['prop']
            x=rng.uniform(a,b) if scale>=1 or old<a or old>b else old+rng.gauss(0,scale*(b-a))
            x=min(b,max(a,a+dx*round((x-a)/dx)))
            q[gene]=int(x) if isinstance(dx,int) else round(x,5)
        if name=='mount':
            if q['arch']!='B' and q['pivotZ']<-46:q['pivotZ']=-30
            if q['arch']=='A' and abs(q['station']-q['boom'])<55:q['station']=q['boom']+65
        if name=='span' and scale>=1:q['span']=rng.choice([v for v in range(1300,1801,100) if v!=q['span']])
        if name=='tail-arm' and rng.random()<.4:q['tailZ']=-78
        if name=='ducts':
            if q['duct']=='scoop':
                q['inW']=min(q['inW'],27)
                q['boreW']=min(q['boreW'],22)
            else:q['boreW']=max(q['boreW'],26)
            # A straight line frequently intersects the battery or camera.
            # Bias exploration toward the bounded low-curvature path.
            if scale>=1 and rng.random()<.75:q['route']='arc'

def features(p):
    q=flat(p)
    for g in ('prop','rearProp','blades','rearBlades'):
        q[g]=10 if 'rop' in g else 2
    if p['foil']!='G4':q['tipCamber']=1
    if p['arch']!='A':q['fillet']=1
    if p['arch']=='B':q['pivotZ']=-46
    # Limit the contribution of large multi-parameter families to novelty.
    # Otherwise duct profiles would dominate differences in wing and tail shape.
    return [((q[g]-a)/(b-a))*POD_WEIGHT.get(g,1) for g,(a,b,_) in BOUNDS.items()]+[
        float(q[g]==v)*POD_WEIGHT.get(g,1) for g,choices in CHOICES.items()
        if g not in ('blades','rearBlades') for v in choices]

POD_WEIGHT={gene:1/math.sqrt(len(FAMILIES[f])) for f in POD_FAMILIES for gene in FAMILIES[f]}
POD_WEIGHT.update(duct=.75,fins=.55)

def _rough(p):
    # Inexpensive necessary checks only. A mesh slot still requires build().
    if p['span']>1800 or p['station']>=p['span']/2-48:return 'span'
    if p['chord']*(.15+.85*p['taper'])<177:return 'thin tip'
    if p['tailX']-.5*p['tailChord']<p['rearX']+12.7*(p['rearProp'] or p['prop'])+11:return 'tail clearance'
    if p['rearX']-25-(477+165*(p['after']-1))<9:return 'aft pod'
    if p['arch']=='A' and abs(p['station']-p['boom'])<45:return 'mount'
    if p['arch']!='B' and not -46<=p['pivotZ']<=-26:return 'pivot'
    if p['tailZ']>p['fin']-92:return 'tail height'
    return None


def propose(generation,parents,seed,count=32,history=(),preflight=True,progress=None):
    from search519 import propose
    return propose(generation,parents,seed,count,history,preflight,progress)
