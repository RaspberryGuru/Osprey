"""Export one unmodified G025 half-domain with all faces, fluxes and FP64 fields.
Developer-only Linux pipeline. run.sh on the Mac needs no Python."""
from pathlib import Path
import argparse
import re
import struct
import numpy as np
from mesh import array,field,ghost_values

N,NI,NF=446280,1372465,1404642

def morton(c):
    """Stable, 20 bits/axis. Only integer sort keys are quantized."""
    scaled=(c-c.min(axis=0)) / np.ptp(c, axis=0).max()
    xyz=(scaled*((1<<20)-1)).astype('uint64')
    keys=np.zeros(len(c),dtype='uint64')
    for k in range(20):
        for axis in range(3):
            keys |= ((xyz[:,axis]>>k)&1)<<(3*k+axis)
    return np.argsort(keys,kind='stable').astype('<i4')

def velocity(t,wall):
    u=field(t/'U',3)
    data=(t/'U').read_bytes().split(b'boundaryField')[-1].decode()
    for name,kind in [('far','fixedValue'),('outlet','zeroGradient'),('mid','symmetry'),('body','noSlip')]:
        assert re.search(r'\b'+name+r'\s*\{\s*type\s+'+kind+';',data)
    far=re.search(r'\bfar\s*\{[^}]+value\s+uniform\s+\(([^)]*)\)',data)
    ghost=u[wall].copy()
    ghost[:2016]=np.fromstring(far[1],sep=' ')
    ghost[2304:7784,1]=0.
    ghost[7784:]=0.
    return np.vstack([u,ghost]).T

def face_flux(t):
    data=(t/'phi').read_bytes()
    flux=np.zeros(NF,dtype='<f8')
    internal,pos=array(data,'<f8')
    flux[:NI]=internal
    for first,last in [(0,2016),(2016,2304)]:
        patch,pos=array(data,'<f8',1,pos)
        assert len(patch)==last-first
        flux[NI+first:NI+last]=patch
    assert len(re.findall(rb'value\s+uniform\s+0;',data[pos:]))==2
    assert np.all(flux[NI+2016:NI+2304]>0)
    return flux

def sample(wall,samples):
    if samples==N:return np.arange(N,dtype='<i4')
    boundary=np.unique(wall)
    assert len(boundary)<samples<N
    interior=np.setdiff1d(np.arange(N),boundary)
    # Include every boundary-adjacent cell and a reproducible interior sample.
    other=np.random.default_rng(5216).choice(interior,samples-len(boundary),replace=False)
    return np.sort(np.r_[boundary,other]).astype('<i4')

def export(case,step,divpath,dest,samples):
    poly=case/'constant/polyMesh'
    t=case/str(step)
    owner,neigh=(array((poly/k).read_bytes())[0] for k in ('owner','neighbour'))
    boundary=(poly/'boundary').read_text()
    assert [int(x) for x in re.findall(r'nFaces\s+(\d+);',boundary)]==[2016,288,5480,24393]
    assert len(owner)==NF and len(neigh)==NI
    wall=owner[NI:]
    points=field(poly/'points',3)
    faces=(poly/'faces').read_bytes()
    off,end=array(faces)
    ids=array(faces,offset=end)[0]
    assert len(off)==NF+1 and len(points)==513461 and len(ids)==5692539
    centres=field(t/'C',3)
    volume=field(t/'V')
    p=field(t/'p')
    pressure=np.r_[p,ghost_values(poly,t/'p',owner,NI,p)]
    state=np.vstack([pressure,velocity(t,wall)])
    assert len(p)==len(volume)==len(centres)==N and state.shape==(4,N+NF-NI)
    permutation=morton(centres)
    check=sample(wall,samples)
    refs=np.column_stack((field(t/'grad(p)',3),field(t/'grad(U)',9).reshape(-1,3,3)
                          .transpose(0,2,1).reshape(-1,9),np.fromfile(divpath,'<f8').reshape(-1,3)))
    with open(dest,'wb') as out:
        out.write(struct.pack('<8s4i',b'OSPREY16',step,len(check),len(points),len(ids)))
        for a in (owner,neigh,off,ids,points,centres,volume,face_flux(t),state,permutation,check,refs[check]):
            assert np.isfinite(a).all() and a.dtype in (np.dtype('<i4'),np.dtype('<f8'))
            a.tofile(out)
    print(dest,step,len(check),'reference rows including',len(np.unique(wall)),'boundary cells')

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('case',type=Path)
    ap.add_argument('step',type=int,choices=[240,245])
    ap.add_argument('div',type=Path)
    ap.add_argument('out',type=Path)
    ap.add_argument('--samples',type=int,default=N)
    a=ap.parse_args()
    export(a.case,a.step,a.div,a.out,a.samples)
