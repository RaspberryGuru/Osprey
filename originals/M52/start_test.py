from cases import *
ops=Ops()
for name in ['air2','fine']:
    gs,meta=prepare(name)
    print(name,meta,flush=True)
    s=Stepper(gs,ops)
    h=s.advance(1)
    print('FIRST',name,h,flush=True)
    assert np.isfinite(h).all()
    np.savetxt(name+'_start.csv',h,delimiter=',')
    del s,gs
