"""Extract aerodynamic coefficients and blade stations from APC's Feb 2026 files."""
import hashlib, json, re, urllib.request, zipfile
from pathlib import Path
from tempfile import gettempdir
out=Path(__file__).resolve().parent
hashes={'PE0-FILES':'85a97375dd9ffaeb38022cef1b5d79ac86c56f2960e9917369ad0e55ce37df38','PERFILES':'fdeaee160617b4006c6a96335050091af4349a1dd33362a1b1b6e74dfa77561f'}
def archive(name):
    p=Path(gettempdir())/('osp-'+name+'.zipx')
    if not p.exists():
        urllib.request.urlretrieve(f'https://www.apcprop.com/wp-content/uploads/2026/02/{name}_WEB-202602.zipx',p)
    assert hashlib.sha256(p.read_bytes()).hexdigest()==hashes[name]
    z=zipfile.ZipFile(p)
    return lambda suffix:z.read(next(s for s in z.namelist() if s.endswith('/'+suffix))).decode('latin1')
perf,shape=archive('PERFILES'),archive('PE0-FILES')
names="""7x4E 7x5E 7x6E 7x7E 7x9E 8x4E 8x6E 8x8E 9x45E 9x6E 9x75E 9x8E-3 9x9E
10x5E 10x6E 10x7E 10x8E 10x10E 11x55E 11x7E 11x7E-3 11x8E 11x85E 11x10E
12x6E 12x7E-3 12x8E 12x10E 12x12E 8x45MR 9x45MR 10x45MR 10x55MR 11x45MR 11x55MR 12x45MR 12x55MR""".split()
props=[]
for name in names:
    fname='PER3_'+name+'.dat'
    shapeFile=name+'-PERF.PE0'
    dat=perf(fname)
    pe=shape(shapeFile)
    R=float(re.search(r'RADIUS:\s*([.\d]+)',pe)[1])
    hub=float(re.search(r'HUBRAD:\s*([.\d]+)',pe)[1])
    blades=int(re.search(r'BLADES:\s*(\d+)',pe)[1])
    d,pitch,kind=re.match(r'(\d+)x(\d+)(E|MR)',name).groups()
    d=int(d)
    pitch=int(pitch)
    if pitch>20:pitch/=10
    cap=(150000 if kind=='E' else 105000)/d
    geom=[]
    for row in pe.splitlines():
        if len(row.split())!=14: continue
        try:r,c,*more=map(float,row.split())
        except ValueError:continue
        if hub<=r<=R+1e-5 and (not geom or r/R>geom[-1][0]+1e-6):
            geom.append([round(r/R,7),round(c/R,7),more[6]])
    assert len(geom)>10 and geom[-1][0]>.97 and blades==(3 if name.endswith('-3') else 2),name
    curves=[]
    for part in dat.split('PROP RPM =')[1:]:
        rpm=int(part.split()[0])
        if rpm>cap+1000:continue
        points=[]
        for line in part.splitlines()[1:]:
            try:_,j,_,ct,cp=map(float,line.split()[:5])
            except ValueError:continue
            if not points or j>points[-1][0]:points.append([j,ct,cp])
        assert len(points)>5
        curves.append(dict(rpm=rpm,points=points,file=fname))
    assert len(curves)>=4
    props.append(dict(id='apc-'+name,source='APC',name=f'APC {d}×{pitch:g}{kind}'+(' · 3B' if blades==3 else ''),diameter=d,diameterIn=2*R,pitch=pitch,blades=blades,geometry=geom,curves=curves,maxRPM=cap,geometryFile=shapeFile,simulationDate=dat.splitlines()[2].strip(),geometryDate=pe.splitlines()[2].strip()))
(out/'apc.json').write_text(json.dumps(props,separators=(',',':')))
print(len(props),'propeller maps,',sum(len(p['curves']) for p in props),'sweeps')
