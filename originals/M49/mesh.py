import numpy as np,json,csv
from pathlib import Path
from wing import transform,minimum,evaluate,cols

def population():
    controls=json.loads(Path('controls.json').read_text())
    with open('generation2.csv') as f: entries=[r for r in csv.DictReader(f) if r['eligible']=='1']
    # Recheck 1 mm clearance before sending inherited 8 mm samples to the solver.
    pool={}
    for cluster in range(3):
        group=sorted([r for r in entries if int(r['cluster'])==cluster],key=lambda r:float(r['wing_N']))
        pool['winner'+str(cluster+1)]=group[:6]
        pool['random'+str(cluster+1)]=list(np.random.default_rng(4709+cluster).permutation(group[6:])[:5])
    keys=list(pool)
    candidates=[r for k in keys for r in pool[k]]
    vectors=np.array([[float(r[c]) for c in cols] for r in candidates])
    predictions=evaluate(np.vstack((np.zeros(4),vectors)))
    gaps=minimum(vectors).min(1)
    for key in keys:
        for row in pool[key]:
            j=candidates.index(row)
            if gaps[j]<.5 or not predictions[j+1,-1]: continue
            controls[key]=dict(p=vectors[j].tolist(),angle=float(8+predictions[j+1,0]-predictions[0,0]),
                index=int(row['index']),cover=float(gaps[j]),cluster=int(row['cluster']),
                predicted_dD=float(predictions[j+1,3]-predictions[0,3]))
            break
        if key not in controls:raise ValueError('No eligible member '+key)
    return controls

def raster(p,dx):
    # Use a half domain and +z parity rays. The cap below y=0 stays outside.
    with np.load('surface.npz') as a: tri=transform(a['xyz'].astype(float),p)[a['faces']]
    X,Y,Z=int(np.ceil(3.2/dx/32))*32,int(np.ceil(1.55/dx)),int(np.ceil(1.6/dx))
    assert X*Y*Z*19<2**31
    x0,z0=-1.2,-.8
    # Tiny sub-cell offset avoids exact coincidences on voxel vertices.
    x0+=dx*1.321e-5
    lo=tri.min(1);hi=tri.max(1)
    ix=np.maximum(0,np.ceil((lo[:,0]-x0)/dx-.5).astype(int))
    iy=np.maximum(0,np.ceil(lo[:,1]/dx-.5).astype(int))
    w=np.maximum(0,np.floor((hi[:,0]-x0)/dx-.5).astype(int)-ix+1)
    h=np.maximum(0,np.floor(hi[:,1]/dx-.5).astype(int)-iy+1)
    count=w*h
    t=np.repeat(np.arange(len(count)),count)
    off=np.arange(len(t))-np.repeat(count.cumsum()-count,count)
    x=ix[t]+off%w[t];y=iy[t]+off//w[t]
    a,b,c=tri[t].transpose(1,0,2)
    b=b-a;c=c-a
    rx=x0+(x+.5)*dx-a[:,0];ry=(y+.5)*dx-a[:,1]
    det=b[:,0]*c[:,1]-b[:,1]*c[:,0]
    with np.errstate(divide='ignore',invalid='ignore'):
        u=(rx*c[:,1]-ry*c[:,0])/det
        v=(ry*b[:,0]-rx*b[:,1])/det
        ok=(abs(det)>1e-16)&(u>=0)&(v>=0)&(u+v<=1)
    hit=(a[ok,2]+u[ok]*b[ok,2]+v[ok]*c[ok,2])
    z=np.ceil((hit-z0)/dx-.5).astype(int)
    mask=np.zeros((Z,Y,X),np.uint8)
    np.bitwise_xor.at(mask,(z,y[ok],x[ok]),1)
    np.bitwise_xor.accumulate(mask,axis=0,out=mask)
    if mask[-1].any() or not 0.010<mask.sum()*dx**3<.035:
        raise ValueError('Open or implausible flow surface')
    return mask,x0,z0
