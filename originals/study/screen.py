"""Run with Python 3. All power inputs are illustrative battery-side watts."""
import csv
from itertools import product
from pathlib import Path

def write(name, rows):
    with Path(__file__).with_name(name+'.csv').open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=rows[0], lineterminator='\n')
        w.writeheader()
        w.writerows({k:round(v,3) for k,v in row.items()} for row in rows)

def mission(capacity, reserve, hover, transition, cruise, compute):
    available = 216 * capacity * (1-reserve) - 2
    # Propulsion phases in minutes. Avionics and compute run throughout.
    noncruise = (2*hover + transition)/60
    base = noncruise + cruise*57/60 + 10
    return dict(capacity_fraction=capacity,reserve_fraction=reserve,vertical_W=hover,
                transition_W=transition,cruise_prop_W=cruise,compute_W=compute,
                airborne_budget_Wh=available,mission_Wh=base+compute,
                max_compute_W=available-base,margin_Wh=available-base-compute)

if __name__ == '__main__':
    rows = [mission(*args) for args in product([.8,.9,1],[.1,.2,.3],
            [400,600],[300,450],[60,80,100,120],[15,30,45])]
    assert len(rows)==432
    assert abs(mission(1,.2,0,0,0,0)['airborne_budget_Wh']-170.8)<1e-8
    assert all(abs(r['margin_Wh']+r['mission_Wh']-r['airborne_budget_Wh'])<1e-8 for r in rows)
    write('mission',rows)
    write('backup',[dict(seconds=t,critical_W=c,compute_W=p,energy_Wh=t*(c+p)/3600)
                    for t,c,p in product([60,180,300],[10,20,30],[0,15,30,45])])
    for row in rows:
        if list(row.values())[:3]==[.9,.2,400] and row['transition_W']==300 and row['compute_W']==30:
            print(row['cruise_prop_W'],row['max_compute_W'],row['margin_Wh'])
