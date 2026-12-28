import base64, gzip, html
@lru_cache(1)
def mesh_data():
    C,A,own,_,a,b,first=surface(template(6))
    repeat=np.diff(np.r_[first,len(a)])
    tri=np.stack([np.repeat(C,repeat,axis=0),b,a],axis=1)
    pts,indices=np.unique(tri.reshape(-1,3),axis=0,return_inverse=True)
    return pts,indices.reshape(-1,3)
def export_surface(v):
    pts,idx=mesh_data()
    tri=morph(pts,v)[idx]*1000
    tri=np.concatenate([tri,tri[:,::-1]*[1,-1,1]])
    normals=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
    model=np.zeros(len(tri),dtype=[('normal','<3f4'),('triangle','<9f4'),('attr','<u2')])
    model['normal']=normals/np.maximum(np.linalg.norm(normals,axis=1)[:,None],1e-12)
    model['triangle']=tri.reshape(-1,9)
    path=output/'screening-mm.stl'
    with path.with_suffix('.partial').open('wb') as stream:
        stream.write(b'Osprey M5.6 CFD envelope mm, no fabrication'.ljust(80))
        stream.write(len(tri).to_bytes(4,'little'))
        stream.write(model.tobytes())
    path.with_suffix('.partial').replace(path)
    dump(output/'design.json',dict(mode=MODE,baseline='box' if TEST else 'A07 curve N6',v=v,
         axes=['nose length','nose width','shoulder reach','shoulder height','rear hub chord','bridge chord']))
    def enc(a): return base64.b64encode(a.tobytes()).decode()
    basepts=enc(pts.astype('<f4'))
    indices=enc(idx.astype('<u4'))
    samples=[]
    for row in records():
        s=row['spec']
        if row['ok'] and s['n']==6 and s['dt']==1 and not s['e'] and s['alpha']==2:
            samples.append([digest(s)[:7],s['v'],row['D'],row['L']])
    # Sparse displacement basis. Ignore displacements smaller than 0.5 micrometres.
    basis=[]
    for axis in np.eye(6):
        delta=morph(pts,axis)-pts
        j=np.where(np.any(abs(delta)>5e-7,axis=1))[0]
        basis.append([enc(j.astype('<u4')),enc(delta[j].astype('<f4'))])
    meta=dict(pts=basepts,idx=indices,axes=basis,samples=samples,choice=digest(spec(v))[:7],name=MODE)
    (output/'geometry.html').write_text(VIEW.replace('/*LIB*/',gzip.decompress(base64.b64decode(THREE)).decode()).replace('/*DATA*/',json.dumps(meta)))

def publish(status):
    rr=records()
    flat=[]
    for r in rr:
        obj={**r,**r['spec'], 'id':digest(r['spec'])[:7]}
        del obj['spec']
        flat.append(obj)
    cols=sorted(set().union(*(r.keys() for r in flat)))
    buf=io.StringIO()
    writer=csv.DictWriter(buf,fieldnames=cols)
    writer.writeheader();writer.writerows(flat)
    (output/'loads.csv').write_text(buf.getvalue())
    roles={digest(spec(ZERO))[:7]:'Reference'}
    for gen in state['rounds']+[state['pending']]:
        if gen:
            for row in gen['tasks']: roles[digest(spec(row['v']))[:7]]=row['group']+' / '+row['rank']
    title='BOX • Software test only' if TEST else 'A07 • Provisional screening'
    page=DASH.replace('TITLE_',title).replace('STATUS_',html.escape(status)).replace('TIME_',heartbeat())
    page=page.replace('STATS_',f"{len(rr)} cases  ·  {len(state['rounds'])} rounds  ·  {len(state['pairs'])} paired effects")
    review=[]
    for k,gen in enumerate(state['rounds'],1):
        for entry in gen['finalists']:
            def summary(stats):
                if not stats: return '—'
                return ('%+.3f%% · %.2f° · %.2f W'%(stats['gain']*100,stats['angle'],stats['W_aero']))
            control=entry.get('control',{}).get('trim_travel_fraction')
            review.append([str(k),digest(spec(entry['v']))[:7],summary(entry['coarse']),summary(entry.get('fine')),
                           ('%.1f%%'%(control*100)) if control is not None else '—',
                           str(entry.get('absolute_grid_pass','—')),str(entry['v']==gen['best'])])
    lines=''.join('<tr>'+''.join('<td>'+html.escape(v)+'</td>' for v in row)+'</tr>' for row in review)
    page=page.replace('REVIEW_',lines).replace('ROWS_',json.dumps(flat)).replace('ROLES_',json.dumps(roles))
    (output/'dashboard.html').write_text(page)
def package():
    name='Osprey-M56-'+MODE+'.zip'
    with zipfile.ZipFile(work/name,'w',zipfile.ZIP_DEFLATED) as z:
        for path in list(output.glob('*'))+list(CACHE.glob('*')):
            if path.suffix in ('.html','.json','.stl','.csv','.log') and path.is_file():
                z.write(path,str(path.relative_to(output)))
    dest=output/name
    shutil.copyfile(work/name,dest.with_suffix('.partial'))
    dest.with_suffix('.partial').replace(dest)
    print('Report',dest)
DASH="""<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width, initial-scale=1">
<title>Osprey | Screening</title>
<style>body{background:#f4f6f4;color:#143443;font:15px system-ui;margin:4vw}h1{font-size:32px;letter-spacing:-1px}h4{letter-spacing:3px;color:#0a766e}section{padding:18px;background:white;overflow:auto;border-top:3px solid #147870}table{width:100%;border-collapse:collapse;font:14px monospace;text-align:right;white-space:nowrap}th,td{padding:10px;border-bottom:1px solid #d9e4e3}th{cursor:pointer;color:#00695d}tr:hover{background:#d6efeb}select{padding:8px}p{line-height:1.6}.bad{color:#ad4721}</style>
<h4>OSPREY &nbsp; / &nbsp; M5.6</h4><h1>TITLE_</h1><p>STATUS_ · TIME_<br>STATS_</p>
<section><b>Finalist review</b><p>Drag saving vs reference · angle at matched lift · aerodynamic power. A dash indicates missing or unusable data. Travel is a trim estimate. Box values have no flight meaning.</p>
<table><tr><th>Round</th><th>Case</th><th>Coarse</th><th>Refined</th><th>Travel</th><th>Grid pass</th><th>Parent</th></tr>REVIEW_</table></section><br>
<section><select id=which><option>2° sweep centre • N6</option><option>All samples</option><option>Refined • N8</option><option>Control probes</option><option>Transient</option></select>
<span> &nbsp; Select a heading to sort. Open geometry.html for 3D comparison.</span>
<table><thead id=head></thead><tbody id=data></tbody></table></section>
<p>Loads use full span at 14 m/s. Hover a row for mutation coordinates. Local q ratios sample the flow near the surfaces. They do not establish servo authority. Look in search.json for the lift-matched comparison and screening gates. Aircraft mesh uncertainty remains open.</p>
<script>
let rows=ROWS_,roles=ROLES_,sort='D',dir=1;
let cols={id:'Case',role:'Source',n:'Grid',alpha:'α °',e:'δ °',D:'D (N)',L:'L (N)',Cm:'Cm',tail_q:'Tail q/q∞',outer_q:'Outer q/q∞',issue:'Review'};
for(let [k,v] of Object.entries(cols)){let th=document.createElement('th');th.textContent=v;th.onclick=()=>{dir=k==sort?-dir:1;sort=k;paint()};head.appendChild(th)}
for(let r of rows)r.role=roles[r.id]||'Follow-up';
function paint(){data.innerHTML='';let group=which.selectedIndex;
for(let r of rows.filter(r=>[r.n==6&&r.alpha==2&&!r.e&&r.dt==1,true,r.n==8,r.e,r.dt<1][group]).sort((a,b)=>dir*((a[sort]>b[sort])-(a[sort]<b[sort])))){
let tr=data.insertRow();tr.title=r.v.join(' / ');if(!r.ok)tr.className='bad';
for(let k in cols){let x=r[k];tr.insertCell().textContent=typeof x=='number'&&!Number.isInteger(x)?x.toFixed(5):x??'—'}}}
which.onchange=paint;paint()</script>"""
