"""Reconstructed Gmsh surface sizing. Input BREP in mm, output in metres."""
from math import tan, radians, hypot
from pathlib import Path
import gmsh as g
import numpy as np


def size(dim, tag, x, y, z, h):
    target = 4.5
    if 40 < y < 320 and -310 < x < 410 and -88 < z < 58:
        target = 2.5
    if z < -129 or x > 480 or x < -435:
        target = 2.5
    if 275 < y < 530:
        target = min(target, 2.25)
    if y > 774:
        target = min(target, 1.55)
    if y >= 90 and -330 < x < 414 and -90 < z < 90:
        k = max(0, 1-(y/290)**2)**4
        l = max(0, (y-774)/126)
        c = 260-70*y/900
        start = 65-c/4-320*k+118*l**3
        end = 65+c*.75+135*k-28*l**4
        a = tan(radians(2*y/900))
        z0 = 40*l**2.35+(start-65)*a-55*k
        z1 = 40*l**2.35+(end-65)*a-59*k
        d = min(hypot(x-start,z-z0), hypot(x-end,z-z1))
        target = min(target, .10+.45*d)
    return min(target, h)


def build():
    g.option.setNumber('General.NumThreads', 3)
    m = g.model
    m.add('A07')
    m.occ.importShapes('A07.brep')
    m.occ.synchronize()
    for k,v in [('MeshSizeExtendFromBoundary',0), ('MeshSizeFromPoints',0),
                ('MeshSizeFromCurvature',14), ('MeshSizeMin',.095), ('MeshSizeMax',5),
                ('Algorithm',6), ('MaxNumThreads2D',3), ('MinimumElementsPerTwoPi',14)]:
        g.option.setNumber('Mesh.'+k, v)
    m.mesh.setSizeCallback(size)
    m.mesh.generate(2)
    nid,p,_ = m.mesh.getNodes()
    xyz = p.reshape(-1,3)*.001
    lookup = np.full(int(nid.max())+1, -1)
    lookup[nid] = np.arange(len(xyz))
    types,_,nodes = m.mesh.getElements(2)
    assert len(types) == 1 and types[0] == 2
    faces = lookup[nodes[0].reshape(-1,3)]
    assert faces.min() >= 0
    edges = np.stack([faces.ravel(),np.roll(faces,-1,axis=1).ravel()],1)
    _,counts = np.unique(np.sort(edges,axis=1),axis=0,return_counts=True)
    assert (counts == 2).all(), 'Open or non-manifold surface'
    v = xyz[faces]
    n = np.cross(v[:,1]-v[:,0],v[:,2]-v[:,0])
    mag = np.linalg.norm(n,axis=1)
    volume = (n*v[:,0]).sum()/6
    assert mag.min() > 0 and volume > 0
    print('Triangles, area (m²), signed volume (m³)', len(faces),mag.sum()/2,volume)
    np.savez_compressed('native.npz',xyz=xyz,faces=faces)
    data = np.zeros(len(v), dtype=[('n','<f4',3),('v','<f4',(3,3)),('att','<u2')])
    data['n'] = n/mag[:,None]
    data['v'] = v
    with open('native.stl','xb') as f:
        f.write(bytes(80))
        f.write(len(v).to_bytes(4,'little'))
        data.tofile(f)


if __name__ == '__main__':
    for output in ('native.npz','native.stl'):
        if Path(output).exists():
            raise FileExistsError(output)
    g.initialize()
    try:
        build()
    finally:
        g.finalize()
