"""Single-thread native Blood. Prepare the call frames once per pressure system."""
import ctypes as c
import gzip,hashlib,json,math,time,statistics
from pathlib import Path

def load():
    meta=json.loads(Path('data/levels.json').read_text())
    raw=bytearray()
    for path in sorted(Path('data').glob('pressure.*.gz')):
        with gzip.open(path,'rb') as f: raw.extend(f.read())
    if hashlib.sha256(raw).hexdigest()!=meta['sha256']: raise ValueError('Pressure data checksum mismatch')
    return meta,raw

def benchmark(libpath,meta,raw,reps=5):
    lib=c.CDLL(libpath)
    buf=(c.c_char*len(raw)).from_buffer(raw)
    args={k:(c.c_void_p(c.addressof(buf)+start),c.c_size_t(count)) for k,(start,count,_) in meta['arrays'].items()}
    scratch={}
    def alloc(key,n):
        x=scratch[key]=(c.c_float*n)()
        args[key]=(c.cast(x,c.c_void_p),c.c_size_t(n))
        return x
    def frame(name,*keys):
        return getattr(lib,name),tuple(w for k in keys for w in (args[k] if isinstance(k,str) else (c.c_int32(k),)))
    sizes=meta['levels']
    n=sizes[0]
    for k in ('d','y','x'):alloc(k,n)
    s=alloc('state',3)
    down,up=[],[]
    for i,size in enumerate(sizes):
        t=str(i)
        alloc(t+'r',size);alloc(t+'z',size)
        if i+1==len(sizes):break
        u=str(i+1)
        alloc(t+'lower',size)
        head=[t+k for k in ('off','col','w','inv','group','r')]
        down.append((*head,t+'z',u+'r'))
        up.append((*head,u+'z',t+'z',t+'lower'))
    v=[frame('pr_down',*keys) for keys in down]+[frame('pr_direct','factor',t+'r',t+'z')]+[frame('pr_up',*keys) for keys in reversed(up)]
    op=['0off','0col','0w','0g']
    v.append(frame('mg_step',*op,'0r','0z','d','y','x','state'))
    cap=meta['cap']
    goal=meta['tolerance']**2
    results=[];fields=[]
    for case in meta['cases']:
        key=case['name']
        first,check=[frame('mg_check',*op,key+'B','0r','y','x','state',j) for j in (1,0)]
        times=[]
        for rep in range(reps+1):
            start=time.perf_counter()
            if first[0](*first[1])!=1: raise ValueError('bad rhs')
            for count in range(1,cap+1):
                for call,params in v:
                    if call(*params)!=1:raise ArithmeticError(call.__name__)
                if not math.isfinite(s[2]):raise ArithmeticError('native nonfinite')
                if s[2]<=goal or count==cap:
                    if check[0](*check[1])!=1:raise ArithmeticError('true residual')
                    if s[2]<=goal:break
            ms=(time.perf_counter()-start)*1000
            if not math.isfinite(s[2]) or s[2]>goal:raise ArithmeticError('Native convergence HOLD')
            if rep:times.append(ms)
            print('Blood',key,rep,'/',reps,'·',count,'cycles · %.3g · %.1f ms'%(math.sqrt(s[2]),ms),flush=True)
        fields.append(bytes(scratch['x']))
        results.append(dict(name=key,cycles=count,residual=math.sqrt(s[2]),samples_ms=times,median_ms=statistics.median(times)))
    return results,b''.join(fields)
