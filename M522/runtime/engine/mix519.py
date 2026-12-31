"""Each component has a menu of representations. Avoid mixing individual
coordinates across discontinuous airfoil, mount or duct representations."""
import random,hashlib,json
from collections import Counter
import pop517 as pop
from founders519 import fresh,MISSION
import structure519,wing519
GROUPS={
    'wing':('span','chord','taper','foil','inc','twist','sweep','dihedral','tip','tipCamber'),
    'mount':('arch','boom','station','pivotX','pivotZ','nacelle','fillet','local'),
    'stabilizer':('tailX','tailZ','tailInc','tailChord','elev'),
    'vertical':('fin','rudder','finShape'),
    'fuselage':('width','height','shape','nose','after','v'),
    'saddle':('blend','crown','wingZ'),
    'bridge':('rearX','rearZ','beamFair','boomFair'),
    'camera':pop.FAMILIES['camera'],
    'duct':pop.FAMILIES['ducts']+('aY','bY','podShape'),
    'vanes':pop.FAMILIES['belly-fins']}
FIXED=('packX','fpga','battery','skin','foam','infill','prop','blades','rearProp','rearBlades','tilt')
assert set(FIXED).union(*GROUPS.values())==set(pop.BASE) and sum(map(len,GROUPS.values()))+len(FIXED)==len(pop.BASE)
def block(p,keys):
    return {k:p.get(k,pop.BASE[k]) if k in ('podShape','finShape') else p[k] for k in keys}
def label(group,p):
    return {'wing':str(p['foil'])+'-'+str(p['span']),'mount':str(p['arch'])+'-'+str(p['boom']),
        'stabilizer':'tail-'+str(p['tailX']),'vertical':p['finShape']+'-'+str(p['fin']),
        'fuselage':'nose-'+str(p['nose']),'saddle':'blend-'+str(p['blend']),
        'bridge':'rear-'+str(p['rearX']),'camera':'x'+str(p['camX']),
        'duct':p['podShape']+'-'+p['duct'],'vanes':str(p['fins'])+'-fin'}[group]
def library(seed,g,pod):
    rng=random.Random(f'components-{seed}-{g}')
    forms={k:[] for k in GROUPS}
    treatments=['ram-quad','split-pair','twin-scoops','ram-bare','fore-camera','recess',
                'aft-quad','fore-pair','after-fairing']
    for i in range(120):
        p=fresh(rng,i,wing519.FAMILIES[(i//6)%5])
        # Each component library samples its own variants. The donor need
        # never fly as a whole, so fit and meshing apply after recombination.
        for group in structure519.GROUPS:
            p.update(structure519.structure(rng.choice(group),p,rng,i))
        p.update(pod(treatments[i%len(treatments)],rng))
        p['finShape']=pop.FIN_SHAPES[i%3]
        p=pop.normalized(p)
        for group,keys in GROUPS.items():
            b=block(p,keys)
            if b not in forms[group]:forms[group].append(b)
    for group in ('camera','duct','vanes'):
        b=block(pop.POD,GROUPS[group])
        if b not in forms[group]:forms[group].append(b)
    return forms
def draw(rng,forms):
    # Constant electronics, payload station, material and cruise-drive inputs.
    p=block(MISSION,FIXED)
    for name,options in forms.items():
        if name=='duct' and rng.random()<.61 or name=='vanes' and rng.random()<.54:
            p.update(block(pop.POD,GROUPS[name]))
        elif name=='camera' and rng.random()<.25:
            p.update(block(pop.POD,GROUPS[name]))
        else:p.update(rng.choice(options))
    return pop.normalized(p)
def variant(block):
    buf=json.dumps(block,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
    return hashlib.sha256(buf).hexdigest()[:12]
def annotate(row,forms,parents):
    # Report exact component matches. A match is only attributed to a parent
    # when its complete geometry block matches. Record shared blocks as such.
    p=row['p'];inherit={};reps={}
    for name,keys in GROUPS.items():
        b=block(p,keys)
        matches=[q['id'] for q in parents if q['id'] in row['parents'] and block(q['p'],keys)==b]
        if matches:source='+'.join(matches)
        elif b in forms[name]:source=f'bank-{forms[name].index(b)+1:03d}'
        elif row['operator'] in ('manual','control'):source='matched pair' if name not in ('duct','camera','vanes') else row['operator']
        else:source='generated'
        inherit[name]=source
        reps[name]=label(name,p)+'/'+variant(b)
    row.update(inheritance=inherit,representations=reps)
def combine(a,b,rng):
    child=dict(a)
    names=rng.sample(list(GROUPS),rng.randint(2,5))
    for group in names:child.update(block(b,GROUPS[group]))
    return pop.normalized(child),names
