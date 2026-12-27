"""Separate reduced-order pitch/force equilibrium, for candidate generation."""
import screen as s
from functools import lru_cache
from scipy.optimize import minimize
import numpy as np
from assess import save
@lru_cache(None)
def evaluate(wash,N,cg=.079):
    W=37.33
    # Wing and tail lift plus integrated XFOIL section moment about wing c/4.
    tail=0.
    for i in range(10):
        w=s.wing(190,-wash,W-tail,N)
        moment=w['moment_Nm']+(cg-.065)*(W-tail)-(.775-cg)*tail
        if abs(moment)<1e-7:break
        tail+=moment/.710
    assert abs(moment)<1e-7
    CL=tail/(s.q*.063)
    tdrag=s.q*.063*(.014+CL**2/(np.pi*6.3*.8))
    return dict(washout_deg=wash,alpha_deg=w['alpha_deg'],tail_N=tail,wing_N=w['wing_N'],tail_drag_N=tdrag,balance_Nm=moment)
def score(x,N,cg=.079):
    z,w=x
    v=evaluate(w,N,cg)
    params=(103-11*z,81,4-z,137+83*z,167+83*z)
    assert s.fits(*params,12)
    pod=s.pod(*params)['pod_N']
    return dict(pod_fraction=z,cg_m=cg,harmonics=N,**v,pod_N=pod,partial_drag_N=v['wing_N']+v['tail_drag_N']+pod)
def run():
    rows=[];trace=[]
    for start in [(0.,0.),(.5,1.),(1.,.5)]:
        for N in [12,24,48]:
            label=str(start)
            def objective(x):
                r=score(x,N)
                trace.append(dict(start=label,**r))
                return r['partial_drag_N']
            fit=minimize(objective,start,method='SLSQP',bounds=[(0,1),(0,2)],options=dict(ftol=1e-9,eps=1e-5))
            rows.append(dict(start=label,success=fit.success,steps=fit.nit,**score(fit.x,N)))
    save('search',rows);save('trace',trace)
    save('cg',[score(x,24,cg) for cg in [.069,.079,.089] for x in [(0.,0.),(.5,1.),(1.,2.)]])
if __name__=='__main__':run()
