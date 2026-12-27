import ctypes as ct, sys, time
from cuts import *
from grid import E
def smooth(seg):
    # Envelope filter with a local quadratic fit. Keep nose, tail and global dimensions fixed.
    from scipy.signal import savgol_filter
    from scipy.spatial import cKDTree
    from scipy.sparse.csgraph import connected_components
    # sort edges into one loop
    a=seg.reshape(-1,2)
    r=cKDTree(a).query(a,k=2)
    assert r[0][:,1].max()<1e-6
    k=0;ids=[]
    for i in seg:
        ids.append(k);k=int(r[1][k^1].sum())-(k^1)
    assert len(set(ids))==len(seg)
    a=a[ids];a=np.roll(a,-a[:,0].argmin(),0)
    d=np.r_[0,np.cumsum(np.linalg.norm(np.diff(np.vstack([a,a[0]]),axis=0),axis=1))]
    t=np.arange(0,d[-1],.1)
    p=np.column_stack([np.interp(t,d,np.r_[v,v[0]]) for v in a.T])
    h=np.minimum(p[:,0]-a[:,0].min(),a[:,0].max()-p[:,0])
    w=np.sin(np.clip((h-4)/13,0,1)*np.pi*.5)**2
    p[:,1]+=w*(savgol_filter(p[:,1],301,2,mode='wrap')-p[:,1])
    return np.stack([p,np.roll(p,-1,0)],axis=1)
def layout(seg,dx,shift):
    # Cartesian links between fluid endpoints that cross the surface are candidate leaks.
    cuts1=list(cuts(seg,dx,shift))
    lo=np.floor(seg.min((0,1))/dx).astype(int)-4
    w,h=np.ceil(seg.max((0,1))/dx).astype(int)-lo+4
    solid=np.zeros((h,w),np.uint8)
    _,_,x,y,r=cuts1[1]
    np.bitwise_xor.at(solid,(y+1-lo[1],x-lo[0]),1)
    solid=np.bitwise_xor.accumulate(solid,axis=0)
    assert not solid[-1].any()
    out=[]
    for cx,cz,x,y,r in cuts1:
        a=(y-lo[1])*w+(x-lo[0]);b=a+cx+cz*w
        u=solid.flat[a];v=solid.flat[b]
        out.append((cx,cz,x,y,r,u,v))
    return solid,lo,out
def run(dx,kind='base',shift=0,trans=10,box=1,fast=1,angle=8,station=600):
    tic=time.monotonic()
    seg=native(station) if 'native' in kind else section(station);c=np.ptp(seg[:,:,0]);n=c/dx
    if 'smooth' in kind:seg=smooth(seg)
    if 'mirror' in kind:seg[:,:,1]*=-1
    X,Z=np.ceil(n*np.array([6.,4.])*box).astype(int)
    off=np.array([X//2-round(seg[:,:,0].min()/dx+n/2),Z//2])
    solid,lo,out=layout(seg,dx,shift)
    tag=np.zeros((Z,X),np.int32)
    h,w=solid.shape;l,b=lo+off
    tag[b:b+h,l:l+w]=-solid.astype(np.int32)
    links={}
    for cx,cz,x,z,r,u,v in out:
        for d in [1,-1]:
            f=(v==0 if d==1 else u==0)
            if 'seal' not in kind:f&=(u!=v)
            j=(z+off[1]+(d==1)*cz)*X+x+off[0]+(d==1)*cx
            for a,g in zip(j[f],(1-r if d==1 else r)[f]):
                if a not in links:links[a]=np.full(19,2.)
                m=(E[:,0]==cx*d)&(E[:,2]==cz*d)
                links[a][m]=min(g,links[a][m][0])
    q=np.array(list(links.values()));q[q>1]=0
    if 'half' in kind:q[q>0]=.5
    tag.flat[list(links)]=np.arange(1,len(q)+1)
    m=0 if 'nodamp' in kind else 8
    outer=2
    mask=np.ones_like(tag,bool);mask[outer:-outer,outer:-outer]=False
    ls=np.flatnonzero(mask|(tag>0) if fast else tag>=0).astype(np.int32)
    U=14/264;steps=int(trans*n/U)
    ca,sa=np.cos(np.deg2rad(angle)),np.sin(np.deg2rad(angle))
    tau=.5+3*1.51e-5/(.001*dx*264)
    F=np.zeros((steps,4));bad=np.zeros(1,np.int32)
    tick=ct.CDLL('./balance.so').tick;tick.restype=None
    M=np.zeros(3*X*Z+3)
    t=(np.arange(steps)+1)*U/n
    k=int(np.count_nonzero(t<=trans/2))
    tick(steps,int(X),int(Z),ct.c_double(U*ca),ct.c_double(U*sa),ct.c_double(tau),m,len(ls),*[ct.c_void_p(a.ctypes.data) for a in [ls,tag,q,F,bad]],fast,ct.c_void_p(M.ctypes.data),k)
    if bad[0]:raise ValueError(('unstable',bad[0],dx,kind))
    cd,cl=2/(n*U**2)*np.array([[ca,sa],[-sa,ca]])@F[:,:2].T
    t=(np.arange(steps)+1)*U/n
    mass=F[:,3]/(n*U)
    name=f'{dx:g}_{kind}_{shift:g}_{box:g}_{angle:g}_{station:g}'
    print(name,steps,round(time.monotonic()-tic,2),'seconds',np.round([cd[t>trans/2].mean(),cl[t>trans/2].mean(),cl[t>trans*.75].mean(),mass[t>trans/2].mean()],7),flush=True)
    cv=np.array([[ca,sa],[-sa,ca]])@M[:2]*2/(n*U**2)/(steps-k)
    avg=np.array([cd[k:].mean(),cl[k:].mean()])
    print('control volume',cv,'wall',avg,'residual',max(abs(cv-avg)),flush=True)
    np.testing.assert_allclose(cv,avg,atol=1e-8,rtol=0)
    d,u,w=M[3:].reshape(3,Z,X)/M[2]
    xx=(np.arange(X)-off[0]+.5)*dx
    zz=(np.arange(Z)-off[1]+.5+shift)*dx
    name+='_rest_'+str(int(trans))+'T'
    np.savez_compressed('raw/'+name+'.npz',cp=d*2/(3*U**2),ux=u/U,uz=w/U,x=xx,z=zz,solid=tag<0,cv=cv,avg=avg)
    return name,np.stack((t,cd,cl,mass),axis=1)
if __name__=='__main__':
    a=sys.argv
    k,h=run(float(a[1]),a[2],*map(float,a[3:5]),**({'box':float(a[5])} if len(a)>5 else {}))
    np.save('raw/'+k,h)
