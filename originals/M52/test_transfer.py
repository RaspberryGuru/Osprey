from flow import *
# Check all interpolation stencil endpoints on every real mesh, including nonconvex corners.
for factor,mm in [(2,6),(3,6),(2,3)]:
 gs=levels(factor,mm)
 interfaces(gs)
 for g,f in zip(gs,gs[1:]):
    assert np.intersect1d(g.active,g.transfer).size==0
    known=np.zeros(g.n,bool);known[g.active]=True;known[g.predict]=True
    x,y,z=np.unravel_index(f.ghost,f.shape)[::-1]
    for dx,dy,dz in np.ndindex(2,2,2):
        xx=(x-1)//2+f.off[0]+dx;yy=np.maximum((y-1)//2+dy,0);zz=(z-1)//2+f.off[2]+dz
        assert known[np.ravel_multi_index((zz,yy,xx),g.shape)].all()
    x,y,z=np.unravel_index(g.transfer,g.shape)[::-1]
    for dx,dy,dz in np.ndindex(2,2,2):
        xx=2*(x-f.off[0])+dx;yy=2*y+dy;zz=2*(z-f.off[2])+dz
        assert f.mask[zz,yy,xx].all()
    print('PASS •',factor,mm,g.mm,f.mm,'parent/child stencils')
