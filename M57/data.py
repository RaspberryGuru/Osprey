REV='M57-1'
ZERO=(0.,)*6
G1=(0.,0.,0.,0.,.9268474217830309,.9719982952008175)
# Reference tuples are (D in N, L in N, Cm), from M5.6 user logs.
SNAP={
ZERO:{(6,0,0):(7.50473,29.73316,-.004739),(6,2,0):(8.23650,37.47660,-.000451),(6,4,0):(9.25821,44.69886,.005896),
      (8,0,0):(6.66456,28.52071,.023006),(8,2,0):(7.33401,36.29111,.022904),(8,4,0):(8.27127,43.41379,.026710)},
G1:{(6,0,0):(7.47659,29.71811,-.004195),(6,2,0):(8.20609,37.46086,-.000004),(6,4,0):(9.23438,44.70905,.005556),
    (8,0,0):(6.63938,28.48853,.023805),(8,2,0):(7.30969,36.26442,.023418),(8,4,0):(8.25033,43.40085,.026896),
    (6,2,4):(8.27259,38.27268,-.049062),(6,2,-4):(8.15927,36.66789,.047663)}}
def sha(x):
    return hashlib.sha256(json.dumps(x,sort_keys=True,allow_nan=False).encode()).hexdigest()
def cid(v,n=6,a=2,e=0):
    return sha(dict(mode='flight',version=1,v=list(map(float,v)),n=n,alpha=a,e=e,dt=1,steps=160))[:20]
def encode(obj):return json.dumps(obj,indent=2,allow_nan=False,default=lambda x:x.tolist())
def save(path,data):
    tmp=path.with_suffix(path.suffix+'.partial')
    tmp.write_bytes(data if isinstance(data,bytes) else data.encode())
    tmp.replace(path)
def write(path,obj):save(path,encode(obj))
def load(p):return json.loads(p.read_text())
def vector(x):
    check(isinstance(x,(list,tuple)) and len(x)==6 and all(type(s) in (int,float) and abs(s)<=1 for s in x),'Bad M5.6 coordinates')
    return tuple(map(float,x))
def reference_store(folder):
    # Accept the live run folder or a report ZIP. Never read executables or field checkpoints.
    if folder.is_dir() and (folder/'search.json').is_file():
        def get(k):
            f=folder/k
            return load(f) if f.is_file() and f.stat().st_size<8000000 else None
        return get,str(folder)
    p=folder if folder.is_file() else folder/'Osprey-M56-flight.zip'
    if not p.is_file():return None,''
    z=zipfile.ZipFile(p)
    prefix=next((f[:-11] for f in z.namelist() if f=='search.json' or f.endswith('/search.json')),None)
    check(prefix is not None,'Missing search.json in M5.6 flight report')
    def get(k):
        try:
            if z.getinfo(prefix+k).file_size<8000000:return json.loads(z.read(prefix+k))
        except KeyError:pass
    return get,str(p)
def read_refs(get,v):
    result={}
    for key in SNAP[ZERO if v==ZERO else G1]:
        n,a,e=key
        target=cid(v,n,a,e)
        row=get('cases/'+target+'.json')
        if not row or row.get('ok')!=True or sha(row['spec'])[:20]!=target:return None
        values=tuple(float(row[k]) for k in ('D','L','Cm'))
        if not np.isfinite(values).all() or min(values[:2])<=0:return None
        result[key]=values
    return result
def select():
    if INPUT_MODE!='logged references only':
        get,src=reference_store(Path(M56_PATH))
        if get:
            state=get('search.json') or {}
            print('M5.6 completed rounds:',len(state.get('rounds',[])),'· pending round:',bool(state.get('pending')))
            base=read_refs(get,ZERO)
            if base:
                for num,gen in reversed(list(enumerate(state.get('rounds',[]),1))):
                    entries=[x for x in gen['finalists'] if x.get('fine')]
                    for item in sorted(entries,key=lambda x:-x['fine']['gain']):
                        v=vector(item['v'])
                        if v==ZERO:continue
                        rr=read_refs(get,v)
                        if rr:return {ZERO:base,v:rr},'M5.6 round '+str(num)+' · '+src
                rr=read_refs(get,G1)
                if rr:return {ZERO:base,G1:rr},'M5.6 first finalist · '+src
        check(INPUT_MODE!='require Drive results','No full A07 + finalist records. Point M56_PATH to the flight folder or its ZIP.')
        print('No complete M5.6 pair at the chosen path. Using the recorded Generation 1 values.')
    return SNAP,'Embedded user log · Generation 1 (rounded)'
def make_plan(refs):
    v=next(x for x in refs if x!=ZERO)
    cases=[]
    # Four central cases first. Then complete both polars and the elevator derivative.
    for n,a,e in [(6,2,0),(8,2,0),(6,0,0),(6,4,0),(8,0,0),(8,4,0),(6,2,4),(6,2,-4)]:
        for geom in ([v] if e else [ZERO,v]):
            cases.append(dict(geometry='A07' if geom==ZERO else 'candidate',v=list(geom),n=n,alpha=a,e=e,
                              id=cid(geom,n,a,e),ref=list(refs[geom][n,a,e])))
    return cases
