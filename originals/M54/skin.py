import gmsh as g,numpy as np,time,sys
from math import *
from pathlib import Path
name=sys.argv[1] if len(sys.argv)>1 else 'native'
g.initialize()
g.option.setNumber('General.NumThreads',3)
m=g.model;m.add('A07')
m.occ.importShapes('A07.brep');m.occ.synchronize()
print('Solids',[(t,m.occ.getMass(3,t)) for d,t in m.getEntities(3)],flush=True)
for k,v in [('MeshSizeExtendFromBoundary',0),('MeshSizeFromPoints',0),('MeshSizeFromCurvature',14),('MeshSizeMin',.095),('MeshSizeMax',5),('Algorithm',6),('MaxNumThreads2D',3),('MinimumElementsPerTwoPi',14)]:
 g.option.setNumber('Mesh.'+k,v)
def size(dim,tag,x,y,z,h):
    target=4.5
    if 40<y<320 and -310<x<410 and -88<z<58:target=2.5
    if z< -129 or x>480 or x< -435:target=2.5
    if 275<y<530:target=min(target,2.25)
    if y>774:target=min(target,1.55)
    if y>=90 and -330<x<414 and -90<z<90:
        b=y;k=max(0,1-(b/290)**2)**4
        l=max(0,(b-774)/126)
        c=260-70*b/900
        start=65-c/4-320*k+118*l**3;end=65+c*.75+135*k-28*l**4
        a=tan(radians(2*b/900))
        z0=40*l**2.35+(start-65)*a-55*k;z1=40*l**2.35+(end-65)*a-59*k
        d=min(hypot(x-start,z-z0),hypot(x-end,z-z1))
        target=min(target,.10+.45*d)
    return min(target,h)
m.mesh.setSizeCallback(size)
m.mesh.generate(2)
nid,p,_=m.mesh.getNodes();p=p.reshape(-1,3)
lookup=np.full(int(nid.max())+1,-1);lookup[nid]=np.arange(len(p))
types,tags,nodes=m.mesh.getElements(2)
assert len(types)==1 and types[0]==2
faces=lookup[nodes[0].reshape(-1,3)];assert faces.min()>=0
v=p[faces]*.001
def stats(f):
 a=np.sort(np.stack([f.ravel(),np.roll(f,-1,axis=1).ravel()],1),1)
 u,c=np.unique(a,axis=0,return_counts=True)
 print('edge valences',np.unique(c,return_counts=True))
stats(faces)
n=np.cross(v[:,1]-v[:,0],v[:,2]-v[:,0]);mag=np.linalg.norm(n,axis=1)
print('surface',len(faces),mag.sum()/2,(n*v[:,0]).sum()/6,mag.min(),flush=True)
np.savez_compressed(name+'.npz',xyz=p*.001,faces=faces)
a=np.empty(len(v),dtype=[('n','<f4',3),('v','<f4',(3,3)),('att','<u2')]);a['n']=n/mag[:,None];a['v']=v;a['att']=0
with open(name+'.stl','wb') as f:
 f.write(bytes(80));f.write(np.uint32(len(v)).tobytes());a.tofile(f)
g.finalize()
