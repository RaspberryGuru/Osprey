from flow import *
def single(ops,h):
    g=Grid(12,(-384,384,0,576,-384,384))
    g.active=idx(g.mask);g.predict=idx(~g.mask)
    plan([g]);s=Stepper([g],ops,speed=0.,coarse=22000)
    z,y,x=np.indices(g.shape)
    m=(abs(x-31.5)<h)&(abs(y-23.5)<h)&(abs(z-(31.5-h))<h)
    u=1.e-5*m.flatten()
    for i,(cx,cy,cz) in enumerate(E):
        w=(12 if i==0 else 2 if i<7 else 1)/36
        g.a[i]=w*(3*u*cz+4.5*(u*cz)**2-1.5*u*u)
    p0=g.a.sum(1)@E[:,2];rows=[]
    # keep disturbance away from the outer sponge by disabling it in this control
    g.fixed=(*g.fixed[:-2],0,0)
    for step in range(9):
        q=g.a.sum(1)
        assert not g.a.reshape(19,*g.shape)[:,:,0,:].any() or step>=7
        rows.append([h,step,(q@E[:,2])/p0,q.sum()/p0])
        if step<8:s.advance(2)
    return rows
if __name__=='__main__':
    ops=Ops();r=np.vstack([single(ops,h) for h in [1,3,6]])
    print(r[8::9]);assert abs(r[:,2]-1).max()<1e-10
    np.savetxt('uniform.csv',r,delimiter=',',header='halfwidth_cells,step,total_Pz,mass_change_per_initial_lattice_impulse',comments='')
