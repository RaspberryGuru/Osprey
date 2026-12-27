"""Unchanged M52 production kernel. Use a cropped, lattice-aligned near field before any wave reaches an outer boundary."""
from flow import *
import csv
def geom(g):
    xyz=np.load(ROOT/'surface.npz')
    tri=((xyz['xyz'].astype(float)-g.origin)/g.dx-.5)[xyz['faces']]
    solid=np.zeros(g.n,bool);solid[g.solid]=True
    stride=np.array([1,g.dim[0],g.dim[0]*g.dim[1]])
    acc=[]
    for i in range(1,19,2):
        e=E[i];p,d=hits(tri,e)
        ok=(p[:,1]>=0)&(p[:,1]+e[1]>=0)
        a=p[ok]@stride;b=a+e@stride
        passed=~(solid[a]|solid[b])
        a0,counts=np.unique(a[passed],return_counts=True)
        # Coordinates of the first intersection per transparent link.
        jj=np.unique(a[passed],return_index=True)[1]
        loc=g.origin*1000+(p[ok][passed][jj]+.5+d[ok][passed][jj,None]*e)*g.mm
        acc.append(np.column_stack([loc,counts,np.full(len(loc),i)]))
        print('direction',i,'crossings',len(a),'fluid-fluid links',len(counts),'odd',sum(counts%2))
    a=np.vstack(acc);x,y,z,c,i=a.T
    np.save('leaks%d.npy'%g.mm,a)
    clean=(y>510)&(x<300)
    print('fluid-solid links',np.count_nonzero(g.q),'bypass links',len(a),'wing beyond 510',sum(clean),'wing >510 aft of x=150',sum(clean&(x>150)))
    print('of vertical wing links beyond y=510, x<300')
    vert=(g.q[:,5]>0)
    X,Y,Z=g.dim;v=g.wall[vert];pos=(np.array(np.unravel_index(v,g.shape))[::-1].T+.5)*g.mm+g.lo
    print('blocked from above',sum((pos[:,1]>510)&(pos[:,0]<300)),'bypass',sum(clean&(i==5)))
def momentum():
    g=Grid(6,(-630,1002,0,1008,-318,240))
    body(g)
    g.active=idx(g.mask);g.predict=np.array([],dtype=np.int32);plan([g])
    s=Stepper([g],Ops(),coarse=44000)
    ref=np.loadtxt('../M52/air2_start.csv',delimiter=',') if Path('../M52/air2_start.csv').exists() else np.loadtxt('air2_start.csv',delimiter=',')
    c=np.cos(np.deg2rad(8));t=np.sin(np.deg2rad(8))
    scale=2*1.204*(g.dx**3)*44000*264.
    j=np.arange(g.n);z=(j//(g.dim[0]*g.dim[1])+.5)*g.dx+g.origin[2]+.052;x=(j%g.dim[0]+.5)*g.dx+g.origin[0]-.079
    rows=[]
    for k in range(10):
        h=s.advance(1)[0]
        # All nonuniform momentum is strictly inside the box at these steps.
        dx=np.zeros(g.n);dz=dx.copy();mass=0.
        for i,(cx,cy,cz) in enumerate(E):
            diff=g.b[i]-g.a[i]
            dx+=diff*cx;dz+=diff*cz;mass+=diff.sum()
        X=scale*dx.sum();Z=scale*dz.sum()
        alt=np.array([X*c+Z*t,Z*c-X*t,scale*(z@dx-x@dz)/(.5*1.204*196*.405*.226815)])
        # Solver uses truncated qS for Cm, check the exact constant here.
        if k<4:np.testing.assert_allclose(h,ref[k],rtol=1e-9,atol=1e-7)
        print(k+1,h,alt,h-alt,'delta mass [kg/s]',-mass*scale/264,flush=True)
        rows.append([k+1,*h,*alt,-mass*scale/264])
        np.testing.assert_allclose(h,alt,rtol=1e-8,atol=1e-7)
    np.savetxt('momentum.csv',rows,delimiter=',',header='step,D_wall_N,L_wall_N,Cm_wall,D_fluid_N,L_fluid_N,Cm_fluid,net_mass_kg_s',comments='')
if __name__=='__main__':
    momentum()
    for m in [6,3]:
        g=levels(2,m)[-1];body(g);geom(g)
