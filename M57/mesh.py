def arr(data,dtype='<f8',count=1,start=0):
    m=re.search(rb'\n(\d+)\n\(',data[start:])
    if not m: raise ValueError('Expected binary OpenFOAM list')
    a=start+m.end(); n=int(m[1])*count
    return np.frombuffer(data,dtype,n,offset=a),a+np.dtype(dtype).itemsize*n

def bump(u):
    return np.maximum(0.,1-u*u)**3

def morph(pts,v,e=0):
    x,y,z=pts.T
    a,b,c,d,f,g=v
    new=pts.copy()
    X,Y,Z=new.T
    # SI. Half span. Nose ends ahead of converter. Preserve y=0 and the tip.
    r=bump((x+.471)/.143)*bump(y/.167)*bump((z+.056)/.183)
    X-=.008*a*r
    Y+=.072*b*y*r
    # Fillet shoulder ahead of spar and outboard of pod.
    r=bump((x+.041)/.093)*bump((y-.146)/.069)*bump((z+.004)/.072)
    X-=.005*c*r
    Z+=.002*d*r
    # Streamwise shaping of bridge and motor hub. Leave blade and arm ends alone.
    r=bump((x-.530)/.067)*bump((z+.015)/.048)
    X+=(x-.53)*r*(.09*f*bump(y/.071)+.14*g*bump((y-.166)/.137))
    # Down-positive, smooth hinge, unchanged fins. A virtual elevator.
    if e:
        h=x-.824
        h=np.where(h<0,0,np.where(h<.002,h*h/.004,h-.001))
        Z-=np.tan(np.deg2rad(e))*h*bump(np.maximum(x-.855,0)/.053)*bump(np.maximum(y-.254,0)/.051)*bump((z+.019)/.046)
    return new

def shape(d,v,e):
    path=d/'constant/polyMesh/points'
    raw=path.read_bytes()
    data,end=arr(raw,count=3)
    xyz=morph(data.reshape(-1,3),v,e)
    with path.open('r+b') as stream:
        stream.seek(end-data.nbytes)
        stream.write(xyz.astype('<f8',copy=False).tobytes())

MESH={6:('curve',1,'d8cbe6f3d15a50cd947cd54102d4d6e4e2a60670f8671c786001a1cb4af8f459'),
      8:('curve8',2,'8b43b6b6614cf85d398178d6edf0fe36ede8fd7d7884f82473bbcfd9fce3c666')}
RAW='https://raw.githubusercontent.com/RaspberryGuru/Osprey/111d8cfb24cd3b2fa9794a9de48f8f61e928fe2a/colab/'
@lru_cache(None)
def template(n):
    mesh,parts,sig=MESH[n]
    pack=fetch([RAW+mesh+'.tar.gz.%02d'%i for i in range(parts)],sig)
    d=Path(tempfile.mkdtemp(dir=WORK))
    with tarfile.open(pack,'r:gz') as tf:
        for m in tf:
            check(m.isfile() and '..' not in Path(m.name).parts and not Path(m.name).is_absolute(),'Unexpected archive member')
            dest=d/m.name
            dest.parent.mkdir(exist_ok=True,parents=True)
            with dest.open('wb') as f:shutil.copyfileobj(tf.extractfile(m),f)
    return d
def prepare(d,case,steps=160):
    shutil.copytree(template(case['n']),d)
    shape(d,case['v'],case['e'])
    t=np.radians(case['alpha'])
    c,h=math.cos(t),math.sin(t)
    u=d/'0/U'
    u.write_text(re.sub(r'uniform \([^)]+\)',f'uniform ({14*c} 0 {14*h})',u.read_text()))
    ctl=d/'system/controlDict'
    s=re.sub(r'dragDir \([^)]+\)',f'dragDir ({c} 0 {h})',ctl.read_text())
    s=re.sub(r'liftDir \([^)]+\)',f'liftDir ({-h} 0 {c})',s)
    s=s.replace('endTime 160;',f'endTime {steps};')
    s=s.replace('writeInterval 80;',f'writeInterval {min(80,steps)};')
    check('simpleFoam' in s and f'endTime {steps};' in s and 'forceCoeffs' in s,'Unexpected template')
    ctl.write_text(s)
