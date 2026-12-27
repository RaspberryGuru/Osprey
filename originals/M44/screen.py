"""Osprey H-tail preliminary screen. Run from any directory."""
from pathlib import Path
from itertools import product
import json,csv,time,math
import numpy as np
from scipy.optimize import root
from scipy.interpolate import RegularGridInterpolator
here=Path(__file__).resolve().parent
equipment=json.loads((here/'equipment.json').read_text())
V=14.
q=.5*1.204*V**2
weight=37.33
Re=[170000,210000,250000]
tables=[np.loadtxt(here/f'polar{r}.dat',skiprows=12) for r in Re]
angles=np.array(sorted(set.intersection(*(set(t[:,0]) for t in tables))))
def polar(column):
    values=[[np.interp(a,t[:,0],t[:,column]) for a in angles] for t in tables]
    return RegularGridInterpolator((Re,angles),values,bounds_error=False,fill_value=None)
cl,cd,cm=polar(1),polar(2),polar(4)

def wing(tip,twist,load=weight,N=12):
    # Symmetric nonlinear lifting line, prescribed first harmonic for equal lift
    b=1.8
    theta=np.arange(1,N+1)*np.pi/(2*N)
    y=np.cos(theta)
    chord=.26+(tip/1000-.26)*y
    re=chord*V/1.51e-5
    assert min(re)>=Re[0] and max(re)<=Re[-1]
    n=np.arange(1,N*2,2)
    s=np.sin(theta[:,None]*n)
    first=load/(q*np.pi*b*b)
    def state(x):
        A=np.r_[first,x[1:]]
        effective=x[0]+twist*y-np.degrees(s@(A*n)/np.sin(theta))
        return A,effective
    def residual(x):
        A,a=state(x)
        return 4*b*(s@A)/chord-cl((re,a))
    sol=root(residual,np.r_[7.,np.zeros(N-1)])
    A,a=state(sol.x)
    if not sol.success or max(abs(residual(sol.x)))>1e-6 or not (angles[0]<=min(a)<=max(a)<=angles[-1]):
        raise ValueError('Unsupported operating point')
    induced=q*np.pi*b*b*sum(n*A*A)
    profile=q*b*np.trapezoid(np.r_[0,chord*cd((re,a))*np.sin(theta)],np.r_[0,theta])
    return dict(moment_Nm=q*b*np.trapezoid(np.r_[0,chord**2*cm((re,a))*np.sin(theta)],np.r_[0,theta]),tip_mm=tip,twist_deg=twist,alpha_deg=sol.x[0],peak_section_deg=max(a),
                induced_N=induced,profile_N=profile,wing_N=induced+profile)

def fits(w,h,p,nose,aft,pad):
    # Fixed top z=-29 and end stations -467,465 mm. Check worst corner per box.
    for name,_,(x,y,z),(dx,dy,dz),_ in equipment:
        u=max(0,(nose-467-x+dx/2+pad)/nose,(x+dx/2+pad-465+aft)/aft)
        if u>=1 or ((abs(y)+dy/2+pad)/w)**p+((abs(z+29+h)+dz/2+pad)/h)**p>(1-u*u)**(p/2):
            return False
    return True

def pod(w,h,p,nose,aft,res=32):
    # Integrate exposed ideal loft by triangulating a quadrant
    t=np.linspace(0,np.pi/2,res+1)
    x=np.r_[-467+nose*(1-np.cos(t)),465-aft*(1-np.sin(t))]
    scale=np.r_[np.sin(t),np.cos(t)]
    pts=np.stack([np.broadcast_to(x[:,None],(len(x),len(t))),
                  np.outer(scale,w*np.maximum(0,np.cos(t))**(2/p)),
                  np.outer(scale,h*np.sin(t)**(2/p))],axis=-1)*.001
    a,b,c,d=pts[:-1,:-1],pts[1:,:-1],pts[1:,1:],pts[:-1,1:]
    wet=2*sum(np.linalg.norm(np.cross(v-a,u-a),axis=-1).sum() for v,u in [(b,c),(c,d)])
    front=4*w*h*1e-6*math.gamma(1+1/p)**2/math.gamma(1+2/p)
    fineness=.932/math.sqrt(4*front/math.pi)
    cf=.455/math.log10(.932*V/1.51e-5)**2.58
    drag=q*wet*cf*(1+60/fineness**3+fineness/400)
    return dict(half_width_mm=w,half_height_mm=h,exponent=p,nose_mm=nose,aft_mm=aft,
                wet_m2=wet,front_m2=front,pod_N=drag)

def save(name,rows):
    with (here/name).open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)

def run():
    start=time.perf_counter()
    wings=[wing(t,k) for t,k in product(range(185,231,5),[0,-.5,-1,-1.5,-2])]
    pods=[]
    grid=list(product([85,92,98,103,110],[73,77,81,86],[2,3,4,6],[137,180,220],[167,210,250,290]))
    for params in grid:
        if fits(*params,8):
            pods.append(dict(**pod(*params),fits_12mm=fits(*params,12)))
    wings.sort(key=lambda x:x['wing_N'])
    pods.sort(key=lambda x:x['pod_N'])
    save('wings.csv',wings)
    save('pods.csv',pods)
    base=wing(190,0)
    original=dict(**pod(103,81,4,137,167),fits_12mm=fits(103,81,4,137,167,12))
    # Preserve fit margin and prefer longer tails among near-ties
    roomy=[p for p in pods if p['fits_12mm']]
    pick=max([p for p in roomy if p['pod_N']<=1.03*roomy[0]['pod_N']],key=lambda p:p['aft_mm'])
    rows=[]
    for label,w,p in [('Round control',base,original),('Pod only',base,pick),('Wing only',wings[0],original),('Combined',wings[0],pick)]:
        rows.append(dict(case=label,**w,**p,partial_N=w['wing_N']+p['pod_N']))
    save('shortlist.csv',rows)
    checks=[]
    for factor,twist in product([.9,1,1.1],[0,-1,-2,-2.5,-3]):
        checks.append(dict(load_N=weight*factor,**wing(190,twist,weight*factor,24)))
    save("sensitivity.csv",checks)
    print(len(grid),len(pods),len(roomy),len(wings)*len(pods),time.perf_counter()-start)
if __name__=='__main__':run()
