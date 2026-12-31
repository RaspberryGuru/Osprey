"""Compact, offline generation review. No Drive paths or external web assets."""
from pathlib import Path
import zipfile, base64, io, json, math
from collections import Counter
from store517 import canonical,read,atomic,sha
from PIL import Image
HERE=Path(__file__).parent

def number(value, width, digits=2, signed=False):
    if value is None:return '—'.rjust(width)
    return format(value, ('+' if signed else '')+str(width)+'.'+str(digits)+'f')


def diversity(record, rows, rejects, plan):
    """Measure geometry actually sampled. Do not treat unused reserves as exclusions."""
    proposals = {a['id']:a for a in plan.get('selected', [])+plan.get('reserve', [])}
    attempted = {a['id'] for a in rows+rejects}
    ranked = {a['id']:a for a in rows}
    excluded = {a['id']:a for a in rejects}
    def describe(a):
        source = {**proposals.get(a['id'], {}), **a}
        p = source.get('p', {})
        shape = {k:p.get(k) for k in ('span','chord','foil','arch','boom','tailX','tailChord','camX','duct','fins','finX')}
        if not shape['fins']:shape['finX']=None
        through = shape['duct'] in ('nose','twin','scoop')
        return dict(id=a['id'],family=source.get('family','—'),**shape,through=through,
                    coupled=bool(through and shape['fins']),guarded=a.get('eligible'))
    def group(pool):
        entries = [describe(a) for a in pool]
        settings = {k:sorted({a[k] for a in entries if a[k] is not None})
                    for k in ('span','chord','foil','arch','boom','tailX','tailChord','camX','duct','fins','finX')}
        return dict(entries=entries,count=len(entries),families=dict(Counter(a['family'] for a in entries)),
                    settings=settings,through=sum(a['through'] for a in entries),
                    coupled=sum(a['coupled'] for a in entries),four=sum(a['fins']==4 for a in entries))
    groups = dict(planned=group(plan.get('selected', [])),
                  reserves_used=group([a for a in plan.get('reserve', []) if a['id'] in attempted]),
                  ranked=group(rows),excluded=group(rejects),parents=group(record['parents']))
    matched=None
    if record['generation']==1 and ({'g001M01','g001BASE'} & (set(proposals)|attempted)):
        def case(cid):
            r=ranked.get(cid)
            if r is None:return dict(id=cid,status='Excluded' if cid in excluded else 'Unavailable')
            return dict(id=cid,status='Guarded' if r.get('eligible') else 'Off trim',
                        **{k:r.get(k) for k in ('power','alpha','command','score','mass_g')})
        manual,base=case('g001M01'),case('g001BASE')
        from pop517 import POD
        def airframe(p):
            return {k:v for k,v in p.items() if k not in POD}
        mp=ranked.get(manual['id'],{}).get('p',{})
        bp=ranked.get(base['id'],{}).get('p',{})
        compatible=bool(airframe(bp) and airframe(mp)==airframe(bp)
                        and all(bp.get(k)==POD[k] for k in ('duct','fins','camX','cam','tiltCam'))
                        and mp.get('duct')=='nose' and mp.get('fins')==4 and mp.get('camX',74)<bp['camX'])
        delta=None
        if compatible and manual['status']==base['status']=='Guarded':
            delta={k:(manual[k]-base[k] if all(isinstance(t[k],(float,int)) and math.isfinite(t[k])
                       for t in (manual,base)) else None) for k in ('power','alpha','command','score','mass_g')}
        matched=dict(manual=manual,base=base,matched_geometry=compatible,delta=delta,convention='M01 minus its fresh clean-belly control at 15 m/s. Watts, degrees, points and grams.')
    return dict(generation=record['generation'],groups=groups,matched=matched,
                notes='Dimensions in mm. Reserve entries count only when attempted. Ranked includes off-trim screens. Parents may carry over from earlier generations. Through includes nose, twin and scoop geometries. Coupled also requires belly fins.')

def diversity_text(d):
    lines=['','Geometry coverage  /  mm. Reserves used overlap ranked and excluded rows.',
           'Group             N  Families  Spans  Chords  Foils  Mounts  Booms  Tail X  Ducts  Duct+fins  Four fins']
    for k,g in d['groups'].items():
        cols=[len(g['settings'][v]) for v in ('span','chord','foil','arch','boom','tailX')]
        counts=[g['count'],len(g['families']),*cols,g['through'],g['coupled'],g['four']]
        lines.append(f"{k:<15}"+''.join(f"{a:>{w}}" for a,w in zip(counts,(4,10,7,8,7,8,7,8,7,11,11))))
    if d['matched']:
        m=d['matched']
        lines+=['',m['convention'],f"M01 {m['manual']['status']}  ·  clean control {m['base']['status']}"]
        if m['delta'] is None:lines.append('Paired differences require matching airframes and two guarded trims.')
        else:lines.append('    '.join(k+' '+number(m['delta'][k],6,3,True) for k in ('power','alpha','command','score','mass_g')))
    return '\n'.join(lines)+'\n'

def text(record,rows,rejects,plan):
    point=record['point']
    width=max(18,max((len(r['family']) for r in rows),default=0))
    lines=[f"Osprey  /  M5.20  /  Generation {record['generation']:03d}",
           f"{plan['stats']['proposals']} proposed  ·  {len(rows)} CFD ranked  ·  {len(rejects)} excluded",
           f"Retained leader {point['id']}   {point['score']:.3f} / 75",
           'G025 is a solver check only. The 12 parent slots use four merit picks and eight picks balancing merit and geometry diversity.',
           'Parent pool   '+'  '.join(x['id'] for x in record['parents']),
           'Powered screening at 15 m/s. Guarded trim is a screening result. HOLD indicates unresolved trim.',
           'The subtotal covers support, elevator travel, endurance, pitch stability and wing layout.',
           'Travel and stability are provisional. Wind (10) and gusts (15) remain ungraded.',
           'Battery power includes 40 W for onboard systems. Propulsion uses a standard 12×10 and 585 KV model.','',
           f"  #  ID          {'Family':<{width}}  /75   Lift 25  Travel 15  Endur 25  Stab 7  Build 3    Batt W   Screen and flags"]
    for i,r in enumerate(rows,1):
        status='Guarded' if r['eligible'] else 'HOLD'
        warnings=list(r.get('flags') or [])
        if r.get('extended_ok') is False:warnings.append('extended mesh warnings')
        lines.append(f"{i:3}  {r['id']:<11} {r['family']:<{width}} {r['score']:6.2f} {r['support']:9.2f} {r['reserve']:10.2f} {r['efficiency']:9.2f} {r['stability']:7.2f} {r['manufacture']:8.2f} {r['power']:9.2f}   {status}  "+', '.join(warnings))
    lines+=['','Trim estimates  /  Forces in N, moments in N·m, angles in degrees and slopes in N·m/degree.',
            'Lift and pitch include thrust. Drag is the wall force. T is per front propeller. Travel assumes ±20°.',
            'Residuals are lift minus weight, drag minus projected thrust, and total pitch. Missing slopes stay open.',
            'ID           Weight   Lift   Drag     Pitch     AoA    Elev   Used %     T   dM/dδ    dM/dα      ΔL       ΔD       ΔM']
    for r in rows:
        util=r.get('util')
        vals=[(r['weight'],7),(r['lift'],6),(r['drag'],6),(r['pitch'],9,4,True),(r['alpha'],7,3,True),
              (r['command'],7,3,True),(None if util is None else util*100,7,1),(r['T'],6),
              (r.get('slope_Nm_deg'),8,4,True),(r.get('stiffness'),8,4,True)]
        lines.append(f"{r['id']:<11} "+' '.join(number(*v) for v in vals+[(v,8,4,True) for v in r['residual']]))
    lines+=['','Pod positions and nominal opening sizes in mm. Positive X is aft. Per-opening width × height.',
        'Flow comes from the final powered center. A dash indicates no passage or unavailable data.',
        'ID           Cam X   Lift Recess  Tilt°   Fins   Fin X Treatment    Route    Inlet   Bore   Outlet    Flow g/s  Imbalance %']
    for r in rows:
        p=r['p']
        f=r.get('passage') or {}
        duct=p.get('duct','off')
        active=duct in ('nose','twin','scoop')
        def size(k):
            return str(p[k+'W'])+'×'+str(p[k+'H']) if active else '—'
        lines.append(f"{r['id']:<11} "+' '.join(number(v,6,0) for v in (
            p.get('camX',74),p.get('cam',0),max(0,p.get('cam',0)-4),p.get('tiltCam',0),
            p.get('fins',0),p.get('finX') if p.get('fins') else None))
            +f" {duct:<10} {(p.get('route','—') if duct in ('nose','twin') else '—'):<9}"
            +' '.join(f"{size(k):>6}" for k in ('in','bore','out'))
            +number(f.get('mass_g_s'),12,3,True)+number(f.get('imbalance_pct'),12,2))
    w=record['wind']
    lines+=['',f"Illustrative wind circuit  /  New leader {rows[0]['id']}  ·  {w['status']}",
            '20 laps at 15 m/s true airspeed. Wind bearings clockwise from outbound. Kinematics only.',
            '153.52 Wh after reserve, 25 Wh and 3 min for other phases, 10% power premium in turns.',
            'Wind km/h   From °   Time min   Need Wh   Margin Wh   Max laps   Max min   Break-even W']
    for q in w.get('routes',[]):
        lines.append(' '.join(number(q.get(k),*fmt) for k,fmt in [
            ('wind_kmh',(9,1)),('from_deg',(8,1)),('airborne_min',(10,2)),('required_Wh',(9,2)),
            ('margin_Wh',(11,2,True)),('max_laps',(10,0)),('max_airborne_min',(9,2)),('break_even_W',(14,2))]))
    if w.get('reason'):lines.append(w['reason'])
    lines+=['','Exclusions']+[r['id']+'   '+r['reason'].replace('\n',' ') for r in rejects]
    return '\n'.join(lines)+'\n'

def photo(path,limit):
    b=path.read_bytes()
    if limit:
        with Image.open(io.BytesIO(b)) as a:
            a.thumbnail((limit,limit))
            f=io.BytesIO();a.save(f,format='WEBP',quality=76);b=f.getvalue()
    return 'data:image/webp;base64,'+base64.b64encode(b).decode()

def write(root,out,record,rows,rejects,plan,anchor,timeline):
    g=record['generation']
    parents=[]
    if g>1:parents+=read(root/f'gen-{g-1:03d}/checkpoint.json')['parents']
    byid={r['id']:r for r in parents}
    review=[]
    for v in rows:
        x={k:v[k] for k in v if k not in ('cases','guard')}
        # Founders are independent entries, including both members of the matched pair.
        x['parents']=[v for v in (x.get('parents') or []) if v!=anchor['id']] if g>1 else []
        base=byid.get(x['parents'][0]) if x['parents'] else None
        x['comparison_id']=base['id'] if base else None
        x['changes']={k:[base['p'].get(k),val] for k,val in v['p'].items() if val!=base['p'].get(k)} if base else None
        x['parent_delta_points']=round(v['score']-base['score'],5) if base else None
        from particle_capture import compact
        x['particleRegions']=compact(out/('c-'+x['id']),x['id'],len(rows))
        for region in x['particleRegions'] or []:
            # A small jet can leave fewer paths than the usual preview sample.
            region['paths']=list(dict.fromkeys(region['paths']))
        review.append(x)
    data=dict(generation=g,rows=review,history=timeline,wind=record['wind'],rejected=len(rejects),proposed=plan['stats']['proposals'])
    data['diversity']=diversity(record,rows,rejects,plan)
    template=(HERE/'gallery517.html').read_text()
    for name,path in [('license','THREE-LICENSE.txt'),('three','three.js'),('spars','spars.js'),('engine','engine.js'),('loft','loft517.js')]:
        src=(HERE/path).read_text()
        if name=='engine':
            used={x['p'].get('podShape','legacy') for x in review}-{'legacy'}
            if used:
                bank=json.loads((HERE/'display520.json').read_text())
                src='const podBank520='+(HERE/'pod520.json').read_text()+';const podVisual520='+json.dumps({k:bank[k] for k in sorted(used)})+';'+src
        template=template.replace('%%'+name+'%%',src)
    for limit in [0,1000,700,460,280]:
        for row in review:
            if limit in (700,460,280):
                for region in row.get('particleRegions') or []:region['paths']=region['paths'][::2]
            row['images']={k:photo(out/('c-'+row['id'])/(k+'.webp'),limit) for k in ('pressure','wake')}
        page=template.replace('%%data%%',canonical(data).decode().replace('<',r'\u003c')).encode()
        if len(page)<10_000_000:break
    else:raise RuntimeError('Review exceeds 10 MB')
    atomic(out/'diversity.json',canonical(data['diversity']))
    atomic(out/'ranking.txt',text(record,rows,rejects,plan)+diversity_text(data['diversity']))
    atomic(out/'gallery.html',page)
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=5) as z:
        z.writestr('gallery.html',page)
        z.write(out/'ranking.txt','ranking.txt')
        z.writestr('generation.json',canonical(record))
        z.writestr('trend.json',canonical(timeline))
        z.writestr('reference.json',canonical(anchor))
        z.writestr('changes.json',canonical([{k:v for k,v in x.items() if k in ('id','family','parents','changes','comparison_id','parent_delta_points','operator','blocks','inheritance','representations','rarity','novelty')} for x in review]))
        z.writestr('exclusions.json',canonical(rejects))
        for p in ('plan.json','preliminary.json','coverage.json','timing.json','diversity.json','selection.json'):
            if (out/p).exists():z.write(out/p,p)
        for v in rows+rejects:
            folder=out/('c-'+v['id'])
            for p in sorted(folder.iterdir()):
                if p.is_file() and p.name.endswith(('.json','.json.gz')):z.write(p,str(p.relative_to(out)))
        for p in ('engine.js','spars.js','mass.js','pod520.json','render517.js','a08b517.json','g025.json'):
            z.write(HERE/p,'geometry/'+p)
        if g==1:z.writestr('geometry/founders.json',canonical([{'id':a['id'],'p':a['p']} for a in plan['selected']]))
    rel=f'share/Osprey-M520-gen-{g:03d}-review.zip'
    b=buf.getvalue();atomic(root/rel,b)
    return rel,sha(b)
