"""Recover the two-degree incidence fit and check load changes between grids."""
import csv
from pathlib import Path
import numpy as np


def smooth(t):
    t = np.clip(t,0.,1.)
    return t*t*(3-2*t)


def move(pts, inc, camber, tail=0):
    """Points in metres, incidence deltas in degrees, camber as a fraction."""
    x,y,z = pts.T
    b = np.minimum(abs(y),.9)
    blend = smooth((abs(y)-.035)/.18)*(1-smooth((abs(y)-.92)/.22))
    fwd = smooth((x+.19)/.17)
    aft = 1-smooth((x-.27)/.21)
    env = blend*fwd*aft*(1-smooth((abs(z)-.063)/.23))
    dz = -np.tan(np.deg2rad(inc))*(x-.065)
    c = .260-.070*b/.9
    l = np.clip((b-.774)/.126,0,1)
    le = .065-c/4+.118*l**3
    te = .065+3*c/4-.028*l**4
    u = np.clip((x-le)/(te-le),0,1)
    dz += camber*c*np.sin(np.pi*u)**2*(1-.68*l**4)
    tail_env = (smooth((x-.654)/.086)*(1-smooth((x-.853)/.091))
                *(1-smooth((abs(y)-.274)/.043))*(1-smooth((abs(z+.018)-.013)/.075)))
    dt = -np.tan(np.deg2rad(tail))*(x-.775)*tail_env
    return pts+np.column_stack([np.zeros((len(z),2)),dz*env+dt])


def load_cases():
    path = Path(__file__).resolve().parents[1]/'M55'/'steady.csv'
    with path.open(newline='') as stream:
        return {(r['case'],r['grid']): r for r in csv.DictReader(stream)
                if r['scheme']=='upwind' and float(r['alpha_deg'])==2}


def fit(cases):
    rows = [cases[name,'N6'] for name in ('baseline','incidence','cambered','balance')]
    x = [[1.,float(r['wing_inc_delta_deg']),float(r['camber_delta_pct']),
          float(r['tail_inc_delta_deg'])] for r in rows]
    y = [[float(r['lift_N']),float(r['Cm'])] for r in rows]
    b = np.linalg.solve(x,y)
    for dc in (0,2.5):
        i,t = np.linalg.solve(b[[1,3]].T,np.array([37.33,0.])-b[0]-dc*b[2])
        print(f'Added camber {dc:.1f}% -> wing {i:.3f}°, stabilizer {t:.3f}°')


def compare(cases, coarse, fine):
    a,b = [cases['curve',grid] for grid in (coarse,fine)]
    def change(key):
        return abs(float(b[key])/float(a[key])-1)
    drag,lift = change('drag_N'),change('lift_N')
    pitch = abs(float(b['Cm'])-float(a['Cm']))
    passed = drag < .02 and lift < .03 and pitch < .01
    print(f'{coarse} to {fine} | drag {drag:.2%} | lift {lift:.2%} | '
          f'abs ΔCm {pitch:.5f} | load change check {passed}')


if __name__ == '__main__':
    data = load_cases()
    fit(data)
    compare(data,'N6','N8')
    compare(data,'N8','N10')
