"""Local pulse across 2:1 transfer, no aircraft and no far-field contact."""
from flow import *
def test(ops,h):
    g=Grid(24,(-720,720,0,960,-720,720))
    f=Grid(12,(-192,192,0,288,-192,192))
    f.mask[:2]=False;f.mask[-2:]=False;f.mask[:,-2:]=False
    f.mask[:,:,:2]=False;f.mask[:,:,-2:]=False
    gs=[g,f];interfaces(gs);plan(gs)
    s=Stepper(gs,ops,speed=0.)
    # compact +z momentum perturbation touches only the fine grid, travels toward z+
    z,y,x=np.indices(f.shape);m=(abs(x-15.5)<h)&(abs(y-11.5)<h)&(abs(z-(27.5-h))<h)
    u=1.e-5*m.flatten()
    for i,(cx,cy,cz) in enumerate(E):
        w=(12 if i==0 else 2 if i<7 else 1)/36
        f.a[i]=w*(3*u*cz+4.5*(u*cz)**2-1.5*u*u)
    # make the overlap consistent
    s.exchange(0,True,False);g.a[:,g.transfer]=g.b[:,g.transfer]
    def measure(grid):
        q=(grid.a[:,grid.active].sum(axis=1))*(grid.dx/f.dx)**3
        return np.array([q.sum(),q@E[:,2]])
    p0=measure(f)[1];rows=[]
    for step in range(9):
        a,b=measure(g),measure(f)
        rows.append([h,step,a[1]/p0,b[1]/p0,(a[1]+b[1])/p0,(a[0]+b[0])/p0])
        assert (g.a.reshape(19,*g.shape)[:,:8]==0).all() and (g.a.reshape(19,*g.shape)[:,-8:]==0).all()
        if step<8:s.advance(1)
    return rows
if __name__=='__main__':
    ops=Ops();r=np.vstack([test(ops,h) for h in [1,3,6]])
    print(r.round(6))
    np.savetxt('interface.csv',r,delimiter=',',header='halfwidth_cells,step,outer_Pz,inner_Pz,total_Pz,mass_change_per_initial_lattice_impulse',comments='')
