# OpenFOAM v1912 packages from different distributions behave differently
# when constructing the forceCoeffs function object. Pin both halves together.
import platform
FOAM_BUILD='1912.200626-1+b1'
if platform.system()!='Linux' or platform.machine()!='x86_64' or not shutil.which('dpkg-deb'):
    raise RuntimeError('Use a Linux x86-64 CPU runtime with dpkg-deb, such as hosted Colab.')
if shutil.disk_usage(work).free < 3*1024**3:
    raise RuntimeError('At least 3 GiB of free local storage required.')
def prepare_foam():
    pins={
        'libopenfoam':'f804a7226daddd197924f151f08340320ecca17b71a9756703c9b58b5bdbb249',
        'openfoam':'c860fc6732b4cf9f942c07ffe304f85a8d6a7f3b0e12d8a8a12a89da0a897b47',
    }
    root=Path(tempfile.mkdtemp(prefix='foam-',dir=work))
    for package,digest in pins.items():
        fname=f'{package}_{FOAM_BUILD}_amd64.deb'
        archive=base/fname
        if not archive.is_file() or hashlib.sha256(archive.read_bytes()).hexdigest()!=digest:
            print('Fetching',fname,flush=True)
            tmp=root/fname
            subprocess.run(['curl','-fsSL','--retry','4','--max-time','200',
                            'https://deb.debian.org/debian/pool/main/o/openfoam/'+fname,
                            '-o',str(tmp)],check=True)
            if hashlib.sha256(tmp.read_bytes()).hexdigest()!=digest:
                raise RuntimeError('Package checksum mismatch for '+fname)
            tmp.replace(archive)
        subprocess.run(['dpkg-deb','-x',str(archive),str(root)],check=True)
    return root/'usr'
foam_usr=Path(os.environ['M56_FOAM']) if os.getenv('M56_FOAM') else prepare_foam()
def foam_env(d):
    # Use the bundled serial Pstream and keep the host Python environment intact.
    return dict(os.environ,PWD=str(d.resolve()),WM_PROJECT_DIR=str(foam_usr/'share/openfoam'),
                FOAM_ETC=str(foam_usr/'share/openfoam/etc'),WM_PROJECT_VERSION='v1912',
                LD_LIBRARY_PATH=f'{foam_usr}/lib/dummy:{foam_usr}/lib',
                OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')
for binary in ('simpleFoam','pimpleFoam','checkMesh','blockMesh'):
    probe=subprocess.run([str(foam_usr/'bin'/binary),'-help'],env=foam_env(Path.cwd()),
                         stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    if probe.returncode or 'scalar=64' not in probe.stdout or 'label=32' not in probe.stdout:
        raise RuntimeError(f'{binary} failed its startup check\n'+probe.stdout[-900:])
print('OpenFOAM',FOAM_BUILD,'· serial · 64-bit scalars · verified packages')
COMMIT = '111d8cfb24cd3b2fa9794a9de48f8f61e928fe2a'
CASES = {'curve': {'sha256': 'd8cbe6f3d15a50cd947cd54102d4d6e4e2a60670f8671c786001a1cb4af8f459', 'parts': ['curve.tar.gz.00']}, 'native6': {'sha256': 'cf4aad932819eeb8d46d6e0e1f3ab55eb5824fc31eb9b4bae124fbd08e31a869', 'parts': ['native6.tar.gz.00']}, 'curve8': {'sha256': '8b43b6b6614cf85d398178d6edf0fe36ede8fd7d7884f82473bbcfd9fce3c666', 'parts': ['curve8.tar.gz.00', 'curve8.tar.gz.01']}, 'curve10': {'sha256': '60c1ec11ea865cd08029c4c6e6e148ab279be522f7bb56ee78aa7f3e03385159', 'parts': ['curve10.tar.gz.00', 'curve10.tar.gz.01']}, 'curve12': {'sha256': '6c925dcbacd9da083c82945fc86cda66023fb3555541cbbfdc76aba2aa292cf2', 'parts': ['curve12.tar.gz.00', 'curve12.tar.gz.01', 'curve12.tar.gz.02']}}
REF = {'native6': {'cells': 338522, 'mean': [8.510390732817502, 37.49956091176606, 0.026819559436999995]}, 'curve': {'cells': 338522, 'mean': [8.236486041381248, 37.47663438885658, -0.00045256706187]}, 'curve8': {'cells': 864685, 'mean': [7.334117486685839, 36.291105234146734, 0.022906293873000003]}, 'curve10': {'cells': 1483511, 'mean': [7.008731136444732, 36.94333857398309, -0.010991918899]}, 'curve12': {'cells': 2373362}}
FIELDS = ['U','p','phi','nut','k','omega']
SCALE = 0.5*1.204*14**2*.405
def ensure(condition,msg):
    if not condition: raise RuntimeError(msg)

def load_case(name):
    info=CASES[name]
    pack=base/('osprey-'+info['sha256']+'.tgz')
    def valid():
        return pack.is_file() and hashlib.sha256(pack.read_bytes()).hexdigest()==info['sha256']
    if not valid():
        print('Fetching',name,flush=True)
        with pack.open('wb') as dest:
            for part in info['parts']:
                url=f'https://raw.githubusercontent.com/RaspberryGuru/Osprey/{COMMIT}/colab/{part}'
                print("Downloading",part,flush=True)
                tmp=work/part
                subprocess.run(['curl','-fsSL','--retry','4','--max-time','200',url,'-o',str(tmp)],check=True)
                with tmp.open('rb') as stream: shutil.copyfileobj(stream,dest)
    ensure(valid(),'Input checksum mismatch. Rerun the cell to download a fresh copy.')
    d=Path(tempfile.mkdtemp(dir=work,prefix=name+'-'))
    with tarfile.open(pack) as tf:
        for m in tf:
            ensure(m.isfile() and not Path(m.name).is_absolute() and '..' not in Path(m.name).parts,'Invalid case file')
            f=d/m.name
            f.parent.mkdir(parents=True,exist_ok=True)
            with f.open('wb') as target: shutil.copyfileobj(tf.extractfile(m),target)
    check=subprocess.run([str(foam_usr/'bin/checkMesh')],cwd=d,env=foam_env(d),stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    (output/(name+'-check.log')).write_text(check.stdout)
    ensure(check.returncode==0 and 'Mesh OK.' in check.stdout,check.stdout[-1500:])
    ensure('scalar=64' in check.stdout and 'label=32' in check.stdout and 'OPENFOAM=1912' in check.stdout,
           'A double precision v1912 build with 32-bit labels is required for this comparison.')
    n=int(re.search(r'\bcells:\s+(\d+)',check.stdout)[1])
    ensure(n==REF[name]['cells'],'Unexpected mesh size')
    print(name, f'{n:,} cells · standard checkMesh passed. Extended geometry warnings remain.',flush=True)
    return d
#@title 3 · Checkpoints and force extraction
# Save fields and history together. Recover only complete, matching generations.
class Paused(Exception): pass
class NumericalFailure(Exception): pass
def guard():
    if time.monotonic()>=deadline: raise Paused('Session limit reached. Increase the cumulative limit to resume.')
def checkpoint(d,key,meta,dirname):
    target=output/key
    target.mkdir(exist_ok=True)
    n=len(meta['history'])
    tmp=work/(key+'.zip')
    with zipfile.ZipFile(tmp,'w',compression=zipfile.ZIP_STORED) as z:
        z.writestr('history.json',json.dumps(meta,allow_nan=False))
        for field in FIELDS: z.write(d/dirname/field,field)
    cp=target/f'{n:06d}.zip'
    staging=cp.with_suffix('.partial')
    shutil.copyfile(tmp,staging)
    with zipfile.ZipFile(staging) as z: ensure(z.testzip() is None,'Checkpoint CRC failure')
    staging.replace(cp)
    tmp.unlink()
    # Keep two generations for this job.
    for f in sorted(target.glob('[0-9]'*6+'.zip'))[:-2]: f.unlink()
def restore(d,key,identity):
    for f in sorted((output/key).glob('[0-9]'*6+'.zip'),reverse=True):
        try:
            with zipfile.ZipFile(f) as z:
                meta=json.loads(z.read('history.json'))
                if meta['id']!=identity or len(meta['history'])!=int(f.stem): continue
                ensure(z.testzip() is None,'Bad CRC')
                fields={field:z.read(field) for field in FIELDS}
                td=d/format(len(meta['history'])*identity['dt'],'.10g')
                td.mkdir(exist_ok=True)
                for field,b in fields.items(): (td/field).write_bytes(b)
                print('Restored',key,'step',int(f.stem),flush=True)
                return meta
        except (KeyError,ValueError,RuntimeError,zipfile.BadZipFile,EOFError) as err:
            print('Unreadable checkpoint',f.name,err)
    return dict(id=identity,history=[],maxCo=0.,local=None)

def segment(d,solver,a,b,dt,template,key):
    guard()
    end=format(b*dt,'.10g')
    s=re.sub(r'\bendTime\s+[^;]+;',f'endTime {end};',template,count=1)
    s=re.sub(r'\bdeltaT\s+[^;]+;',f'deltaT {dt};',s,count=1)
    s=re.sub(r'\bwriteInterval\s+[^;]+;',f'writeInterval {b-a};',s,count=1)
    (d/'system/controlDict').write_text(s)
    log=d/'latest.log'
    with log.open('wb') as stream:
        p=subprocess.Popen([str(foam_usr/'bin'/solver)],cwd=d,env=foam_env(d),stdout=stream,stderr=subprocess.STDOUT)
        try:
            while True:
                guard()
                try:
                    p.wait(timeout=min(25,max(0.1,deadline-time.monotonic())))
                    break
                except subprocess.TimeoutExpired:
                    t=re.findall(r'^Time = (\S+)',log.read_text(errors='replace'),re.M)
                    heartbeat()
                    if t: print(key,'step',round(float(t[-1])/dt),'of block ending at',b,flush=True)
        finally:
            if p.poll() is None:
                p.terminate()
                try: p.wait(timeout=8)
                except subprocess.TimeoutExpired: p.kill(); p.wait()
    text=log.read_text(errors='replace')
    (output/(key+'-latest.log')).write_text(text)
    if p.returncode and 'IOstream "sha1"' in text:
        raise RuntimeError(f'OpenFOAM {FOAM_BUILD} failed during startup. Check {key}-latest.log before resuming.')
    if p.returncode==-8 or ('Floating point exception' in text and p.returncode):
        raise NumericalFailure('floating point exception')
    ensure(p.returncode==0 and '\nEnd' in text,text[-1700:])
    path=d/'postProcessing/loads'/format(a*dt,'.10g')/'coefficient.dat'
    lines=path.read_text().splitlines()
    labels=next(line[1:].split() for line in lines if line.startswith('# Time'))
    columns=[labels.index(k) for k in ['Time','Cd','Cl','CmPitch']]
    data=np.loadtxt(path,usecols=columns,ndmin=2)
    if not np.isfinite(data).all(): raise NumericalFailure('non-finite loads')
    ensure(len(data)==b-a and np.all(np.isfinite(data)) and
           np.allclose(data[:,0],np.arange(a+1,b+1)*dt,atol=1e-9,rtol=0),'Missing or invalid force sample')
    data[:,1:3]*=SCALE
    local=float(re.findall(r'sum local = ([^,]+)',text)[-1])
    peaks=[float(v) for v in re.findall(r'Courant Number mean: \S+ max: (\S+)',text)]
    ensure(np.isfinite(local) and np.isfinite(peaks).all() and (dt==1 or len(peaks)>=len(data)),'Incomplete diagnostics')
    return data.tolist(),local,max(peaks,default=0.),end
