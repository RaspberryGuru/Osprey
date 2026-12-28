_panel=None
def notice(message,warn=False):
    if _panel is None:print(message,flush=True)
    else:_panel.show(message,warn=warn)
class Limit(Exception): pass
def spent():
    return (time.monotonic()-start)*CU_PER_HOUR*1.2/3600
def clock_text():
    return f'{(time.monotonic()-start)/60:.1f} min session'+(f' · {spent():.2f}/{SESSION_CU_LIMIT:g} estimated CU' if CU_PER_HOUR else ' · CU estimate off')
def cap(minutes):
    global deadline
    cost=start+3600*SESSION_CU_LIMIT/(CU_PER_HOUR*1.2) if CU_PER_HOUR else math.inf
    deadline=min(time.monotonic()+minutes*60,cost)
def remaining():
    s=deadline-time.monotonic()
    if s<=0:raise Limit('Session time or CU allowance reached. Results already saved are reusable.')
    return s
def filehash(path):
    with path.open('rb') as f:
        h=hashlib.sha256()
        for b in iter(lambda:f.read(2**20),b''):h.update(b)
    return h.hexdigest()
def fetch(urls,digest):
    target=CACHE/digest
    if target.exists() and filehash(target)==digest:return target
    out=WORK/(digest+'.download')
    with out.open('wb') as s:
        for u in urls:
            notice('Downloading '+u.rsplit('/',1)[-1])
            # A partially transferred chunk is never appended on retry.
            tmp=WORK/'part'
            subprocess.run(['curl','-fsSL','--retry','3','--max-time','240','-o',str(tmp),u],check=True,timeout=remaining())
            with tmp.open('rb') as f:shutil.copyfileobj(f,s)
            tmp.unlink()
    check(filehash(out)==digest,'SHA-256 mismatch. No files from this download were used.')
    out.replace(target)
    return target

def run_process(cmd,path,env,tag,offset=None):
    remaining()
    with path.open('wb') as log:
        proc=subprocess.Popen(cmd,env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        try:
            while True:
                try:
                    refresh=1.5 if offset is not None and _panel and _panel.rich else 20
                    proc.wait(timeout=min(refresh,remaining()))
                    break
                except subprocess.TimeoutExpired:
                    if _panel and offset is not None:
                        _panel.tick(path,offset)
                        continue
                    with path.open('rb') as f:
                        f.seek(max(path.stat().st_size-64000,0))
                        tail=f.read().decode(errors='replace')
                    steps=re.findall(r'^Time = (\d+)',tail,re.M)
                    note='step '+steps[-1] if steps else (tail.strip().splitlines() or ['initializing'])[-1][:100]
                    notice(tag+' · '+note)
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid,signal.SIGTERM)
                try:proc.wait(timeout=6)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid,signal.SIGKILL);proc.wait()
    data=path.read_text(errors='replace')
    check(proc.returncode==0,tag+' exited '+str(proc.returncode)+'\n'+data[-1900:])
    return data
def release():
    deb=fetch(['https://github.com/OmarZaki96/VelaCFD/releases/download/v0.9.0/velacfd-0.9.0-linux-x86_64-cuda.deb'],
              '1f762ec2025b178dac5cc5d637e8c537948a5182b5a14659f58a1cf9081b47ac')
    dest=WORK/'release'
    def unpack(pkg):
        subprocess.run(['dpkg-deb','-x',str(pkg),str(dest)],check=True,timeout=remaining())
    unpack(deb)
    exe=str(dest/'usr/bin/vela')
    # Child-only libraries. Do not upgrade Colab's system glibc or change Python's environment.
    pkgroot='https://deb.debian.org/debian/pool/main/'
    unpack(fetch([pkgroot+'s/scotch/libscotch-7.0_7.0.7-1_amd64.deb'],'583198da3cf00d222fc033204bfa3927dfe32048e64b178d03e1bb3fc9d622ae'))
    lib=dest/'usr/lib/x86_64-linux-gnu'
    env=dict(os.environ,LD_LIBRARY_PATH=str(lib)+':'+os.getenv('LD_LIBRARY_PATH','/usr/lib/x86_64-linux-gnu'))
    linked=subprocess.run(['ldd',exe],env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT).stdout
    cmd=[exe]
    if 'GLIBC_' in linked or 'GLIBCXX_' in linked:
        notice('Preparing Vela compatibility libraries')
        unpack(fetch([pkgroot+'g/glibc/libc6_2.41-12+deb13u5_amd64.deb'],'b59b0625cd1a791375d40dab23a4d5d3d0641e3d0a773501becdc3725b7f99cf'))
        unpack(fetch([pkgroot+'g/gcc-14/libstdc++6_14.2.0-19_amd64.deb'],'ab1fa05837aa7a92aae748fd07a18a35f7d18bb4a71c4724fe2bbf0e32089de0'))
        cmd=[str(lib/'ld-linux-x86-64.so.2'),'--library-path',env['LD_LIBRARY_PATH'],exe]
        env=dict(os.environ)
    return cmd,env
def build_native():
    nvcc=shutil.which('nvcc')
    check(nvcc is not None,'A full CUDA toolkit with nvcc is needed for the native build.')
    targets=subprocess.check_output([nvcc,'--list-gpu-code'],text=True)
    check('sm_'+str(arch) in targets.split(),f'Installed nvcc cannot target sm_{arch}. Use a newer CUDA toolkit or the supported release path.')
    cmake=shutil.which('cmake')
    ver=subprocess.check_output([cmake,'--version'],text=True).split()[2] if cmake else '0.0'
    if tuple(map(int,ver.split('.')[:2]))<(3,24):
        loc=CACHE/'cmake'
        subprocess.run([sys.executable,'-m','pip','install','-q','--target',str(loc),'cmake==3.31.6'],check=True,timeout=remaining())
        cmake=str(loc/'cmake/data/bin/cmake')
    check(shutil.disk_usage(CACHE).free>6*1024**3,'Need at least 6 GiB free for local build.')
    notice('Building Vela for sm_'+str(arch)+'. Compiling from source can take over an hour.')
    pack=fetch(['https://codeload.github.com/OmarZaki96/VelaCFD/tar.gz/refs/tags/v0.9.0'],
               'f4418f591d97ea16e2e5da3c5927694b7df93c45158a01c49fb312a47062e26f')
    src=CACHE/'VelaCFD-0.9.0'
    # Unpack only the pinned source. Native compilation is local to this runtime.
    with tarfile.open(pack,'r:gz') as tf:
        for m in tf:
            if not m.isfile():continue
            p=Path(m.name)
            check(p.parts[0]==src.name and '..' not in p.parts,'Invalid source archive')
            file=CACHE/p
            file.parent.mkdir(parents=True,exist_ok=True)
            value=tf.extractfile(m).read()
            if not file.exists() or file.read_bytes()!=value:file.write_bytes(value)
    folder=CACHE/('build09-sm'+str(arch))
    opts=['-DCMAKE_BUILD_TYPE=Release','-DVELA_ENABLE_CUDA=ON','-DVELA_SINGLE_PRECISION=OFF',
          '-DVELA_ENABLE_MPI=OFF','-DVELA_BUILD_TESTS=OFF','-DVELA_INSTALL_SOLVER_EXECUTABLES=OFF',
          '-DCMAKE_CUDA_ARCHITECTURES='+str(arch),'-DCMAKE_CUDA_COMPILER='+nvcc]
    run_process([cmake,'-S',str(src),'-B',str(folder)]+opts,WORK/'configure.log',os.environ.copy(),'Configure')
    run_process([cmake,'--build',str(folder),'--target','vela_cli','-j','2'],WORK/'compile.log',os.environ.copy(),'Compile')
    return [str(folder/'vela')],os.environ.copy()
def run_solver(command,env,d,log,label,expected='cuda',offset=None):
    txt=run_process(command+['-case',str(d),'-strict','-notices','all'],log,env,label,offset)
    check('VelaCFD 0.9.0' in txt and '('+expected+' backend)' in txt and 'kOmegaSST' in txt and 'simpleFoam' in txt,
          'Solver version, backend or SST mismatch. No CPU fallback is accepted.')
    check(re.search(r'^End\s*$',txt,re.M) is not None,'Incomplete solver output')
    return txt
def get_engine(first):
    check(shutil.disk_usage(CACHE).free>3*1024**3,'Free at least 3 GiB of runtime storage.')
    check(arch>=80 or BUILD_MODE!='release only','This release lacks T4 kernels. Select auto for a native build.')
    paths=['source'] if arch<80 or BUILD_MODE=='source' else ['release']+(['source'] if BUILD_MODE=='auto' else [])
    template(6)
    for kind in paths:
        notice('Testing the '+kind+' build on '+name)
        try:
            cmd,env=release() if kind=='release' else build_native()
            env.update(OMP_NUM_THREADS='1',CUDA_CACHE_MAXSIZE='1073741824')
            with tempfile.TemporaryDirectory(dir=WORK) as tmp:
                d=Path(tmp)/'probe'
                prepare(d,first,2)
                notice('Running two test iterations to verify CUDA and FP64')
                run_solver(cmd,env,d,WORK/(kind+'-probe.log'),'2-step GPU probe')
                fp64(d,2)
                readloads(d,2)
            notice('CUDA verified · 64-bit fields and force trace confirmed')
            return cmd,env,kind,filehash(Path(cmd[-1]))
        except (RuntimeError,subprocess.CalledProcessError,OSError) as err:
            if kind==paths[-1]: raise
            notice('Release probe failed. Trying a native CUDA build. '+str(err)[-420:],warn=True)
