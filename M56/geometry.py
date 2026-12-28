def arr(data,dtype='<f8',count=1,start=0):
    m=re.search(rb'\n(\d+)\n\(',data[start:])
    if not m: raise ValueError('Expected binary OpenFOAM list')
    a=start+m.end(); n=int(m[1])*count
    return np.frombuffer(data,dtype,n,offset=a),a+np.dtype(dtype).itemsize*n

@lru_cache(None)
def template(n):
    return box(n) if TEST else load_case('curve'+('' if n==6 else str(n)))

def bump(u):
    return np.maximum(0.,1-u*u)**3

def morph(pts,v,e=0):
    x,y,z=pts.T
    a,b,c,d,f,g=v
    new=pts.copy()
    X,Y,Z=new.T
    if TEST:
        for u,w,loc in [(a,b,-.4),(c,d,.08),(f,g,.56)]:
            r=bump((x-loc)/.37)*bump(y/.52)*bump(z/.4)
            X+=.04*u*r
            Z+=.025*w*r
        Z-=np.tan(np.deg2rad(e))*np.maximum(x-.38,0)*bump((x-.56)/.4)*bump(y/.5)*bump(z/.4)
    else:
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
    check=subprocess.run([str(foam_usr/'bin/checkMesh')],cwd=d,env=foam_env(d),stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    (output/'last-mesh.log').write_text(check.stdout)
    if check.returncode or 'Mesh OK.' not in check.stdout: return False
    return True

def surface(d,centres=False):
    m=d/'constant/polyMesh'
    xyz=arr((m/'points').read_bytes(),count=3)[0].reshape(-1,3)
    raw=(m/'faces').read_bytes()
    off,i=arr(raw,'<i4')
    idx,_=arr(raw,'<i4',start=i)
    own=arr((m/'owner').read_bytes(),'<i4')[0]
    n,j=map(int,re.search(r'\bbody\s*\{[^}]*nFaces\s+(\d+);\s*startFace\s+(\d+);',(m/'boundary').read_text()).groups())
    C=None
    if centres:
        nb=arr((m/'neighbour').read_bytes(),'<i4')[0]
        cnt=np.bincount(own)+np.bincount(nb,minlength=int(own.max())+1)
        def axis(u):
            a=np.add.reduceat(u[idx],off[:-1])/np.diff(off)
            return (np.bincount(own,a)+np.bincount(nb,a[:len(nb)],minlength=len(cnt)))/cnt
        C=np.column_stack([axis(u) for u in xyz.T])
    verts=idx[off[j]:off[j+n]]
    local=off[j:j+n+1]-off[j]
    first=local[:-1]
    nxt=np.arange(len(verts))+1
    nxt[local[1:]-1]=first
    a,b=xyz[verts],xyz[verts[nxt]]
    area=.5*np.add.reduceat(np.cross(a,b),first,axis=0)
    ctr=np.add.reduceat(a,first,axis=0)/np.diff(local)[:,None]
    return ctr,area,own[j:j+n],C,a,b,first

def metrics(d,step,alpha):
    ctr,A,own,C,*_=surface(d,True)
    field=lambda name,n=1:arr((d/step/name).read_bytes(),count=n)[0]
    P=field('p')[own]
    U=field('U',3).reshape(-1,3)
    ensure(len(C)==len(U) and np.isfinite(U).all(),'Invalid velocity')
    th=np.radians(alpha)
    F=2*1.204*P[:,None]*A
    pressure=F.sum(0)@[np.cos(th),0,np.sin(th)]
    x,y,z=ctr.T
    mask=(x>.824)&(x<.852)&(y<.298)&(abs(z+.019)<.015)
    hinge=abs(((z+.019)*F[:,0]-(x-.824)*F[:,2])[mask].sum())
    tree=cKDTree(C)
    def sample(x,ylim,z):
        pts=np.array(np.meshgrid(np.linspace(*x,6),np.linspace(*ylim,16),z)).reshape(3,-1).T
        dist,ids=tree.query(pts)
        u=U[ids]
        return [float(t) for t in (np.mean(np.sum(u*u,axis=1))/196,np.mean(u[:,0]<0),dist.max())]
    tq,tr,td=sample((.814,.843),(.03,.28),[-.035,-.003])
    wq,wr,wd=sample((.182,.207),(.52,.74),[-.039,.007])
    # Small flow survey across the wake. IDW interpolation and gradients on a regular plane stack.
    axes=[np.linspace(.90,1.02,7),np.linspace(.015,.945,48),np.linspace(-.13,.15,21)]
    grid=np.stack(np.meshgrid(*axes,indexing='ij'),axis=-1)
    ds,ii=tree.query(grid,k=6)
    wt=1/np.maximum(ds,1e-6)**2
    V=(U[ii]*wt[...,None]).sum(-2)/wt.sum(-1)[...,None]
    G=np.stack(np.gradient(V,*axes,axis=(0,1,2)),axis=-1)
    Q=-.5*np.einsum('...ij,...ji->...',G,G)
    curl=np.linalg.norm(G-G.swapaxes(-1,-2),axis=(-1,-2))/np.sqrt(2)
    return dict(pressure_last_N=pressure,hinge_Nm=hinge,tail_q=tq,outer_q=wq,tail_reverse=tr,outer_reverse=wr,
                sample_miss_m=max(td,wd),wake_vorticity95_s=np.percentile(curl,95),wake_Q95_s2=np.percentile(Q,95),
                wake_miss_m=ds[...,0].max())
