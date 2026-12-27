"""A07 outer panel, body-fitted planar C-grid. Coordinates in mm until export."""
from cuts import *
import sys,shutil
def grid(level):
    # tangent and normal targets, maximum arc step, growth
    d0,dn,ds,r=[(.4,.08,6.,1.19),(.1,.02,3.,1.145),(.1,.08,3.,1.19),(.4,.02,6.,1.145)][level]
    p=native(600)[:,0]
    half=len(p)//2
    P=[];S=[]
    for sign,pts in [(-1,p[np.arange(0,-half-1,-1)]),(1,p[:half+1])]:
        s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(pts,axis=0),axis=1))]
        # Limit tangential growth at the two edges
        D=np.minimum(np.minimum(s,s[-1]-s)*.14+d0,ds)
        k=np.r_[0,np.cumsum(2*np.diff(s)/(D[:-1]+D[1:]))]
        t=np.interp(np.linspace(0,k[-1],int(np.ceil(k[-1]))+1),k,s)
        samples=np.column_stack([np.interp(t,s,v) for v in pts.T])
        if sign<0:P.append(samples[::-1]);S.append(-t[::-1])
        else:P.append(samples[1:]);S.append(t[1:])
    wake=np.r_[0,np.cumsum(d0*1.13**np.arange(130))]
    wake=wake[(wake>0)&(wake<1800)]
    wake*=1700/wake[-1]
    w=len(wake)
    tail=P[0][0]+np.column_stack((wake,np.zeros(w)))
    inner=np.vstack([tail[::-1],*P,tail])
    ss=np.concatenate(S)
    radial=np.r_[0,np.cumsum(dn*r**np.arange(127))]
    radial=radial[radial<1800]
    radial*=np.exp(np.linspace(0,np.log(1700/radial[-1]),len(radial)))
    def curve(h):
        # near the nose the radial fan starts at the local leading-edge radius
        l=3.3+50*h/(150+h)
        a=np.arctan(ss/l)
        k=np.minimum(1,np.abs(ss)/np.where(ss<0,-ss.min(),ss.max()))
        a+=(np.sign(ss)*np.pi/2-a)*k**2
        a=np.r_[np.full(w,-np.pi/2),a,np.full(w,np.pi/2)]
        local=h+np.r_[wake[::-1],np.zeros(len(ss)),wake]*.005*np.tanh(h/.45)
        return inner+local[:,None]*np.column_stack([-np.cos(a),np.sin(a)])
    pts=np.array([curve(h) for h in radial])
    # smooth grid lines toward the far field to avoid thin cells downstream
    for it in range(70):
        pts[:,1:-1]+=np.minimum(radial[:,None,None]/1800,.40)*np.diff(pts,2,axis=1)
    return pts,w
def write(level,prefix='Wall'):
    case=Path(prefix+str(level));mesh=case/'constant/polyMesh';mesh.mkdir(exist_ok=True,parents=True)
    pts,w=grid(level);J,I=len(pts)-1,pts.shape[1]-1
    np.save(case/'grid.npy',pts)
    print('grid',I,J,'cells',I*J,'wake',w,'wall min/max mm',np.percentile(np.linalg.norm(np.diff(pts[0,w:-w],axis=0),axis=1),[0,100]),'extent',pts.min((0,1)),pts.max((0,1)),flush=True)
    pts=pts.reshape(-1,2)*.001
    idx=np.arange(len(pts)).reshape(J+1,I+1);idx[0,-w-1:]=idx[0,w::-1]
    unique,idx=np.unique(idx.flatten(),return_inverse=True);pts=pts[unique];idx=idx.reshape(J+1,I+1)
    N=len(pts)
    xyz=np.vstack([np.column_stack([pts[:,0],np.full(N,y),pts[:,1]]) for y in [0,-.01]])
    ints=[];patch={'body':[],'outlet':[],'far':[],'mid':[]}
    for j in range(J):
        for i in range(I):
            k=j*I+i
            a,b=map(int,idx[j,i:i+2]);d,c=map(int,idx[j+1,i:i+2])
            def side(a,b,dest):
                face=(a,b,b+N,a+N)
                if isinstance(dest,str):patch[dest].append((k,-1,face))
                elif dest>k:ints.append((k,dest,face))
            if j==0:side(a,b,'body' if w<=i<I-w else I-1-i)
            side(b,c,'outlet' if i==I-1 else k+1)
            side(c,d,'far' if j==J-1 else k+I)
            if i==0:side(d,a,'outlet')
            patch['mid'].extend([(k,-1,(d,c,b,a)),(k,-1,(a+N,b+N,c+N,d+N))])
    ints.sort()
    def output(file,cls,data):
        (mesh/file).write_text('FoamFile\n{version 2.0; format ascii; class '+cls+'; object '+file+';}\n'+str(len(data))+'\n(\n'+'\n'.join(data)+'\n)\n')
    total=ints.copy();bp=[]
    for k,faces in patch.items():
        kind={'body':'wall','mid':'empty'}.get(k,'patch')
        bp.append(f'{k} {{type {kind}; nFaces {len(faces)}; startFace {len(total)};}}')
        total+=faces
    output('boundary','polyBoundaryMesh',bp)
    output('points','vectorField',['(%.14g %.14g %.14g)'%tuple(x) for x in xyz])
    output('faces','faceList',['4(%d %d %d %d)'%x[2] for x in total])
    output('owner','labelList',[str(x[0]) for x in total])
    output('neighbour','labelList',[str(x[1]) for x in ints])
    base=Path('template')
    for p in base.rglob('*'):
        if p.is_file():
            d=case/p.relative_to(base);d.parent.mkdir(exist_ok=True,parents=True)
            d.write_text(p.read_text().replace('type symmetry;', 'type empty;').replace('endTime 80;', 'endTime 600;').replace('writeInterval 80;', 'writeInterval 200;').replace('Aref 0.2025;', 'Aref 0.0021333333333;').replace('lRef 0.226815;', 'lRef 0.2133333333;').replace('0.079 0 -0.052','0.065 0 0').replace('startFrom latestTime','startFrom startTime'))
if __name__=='__main__':write(int(sys.argv[1]),*sys.argv[2:])
