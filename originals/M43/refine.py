"""Interpolate only inside the 2x2 design box, keeping uncertainty visible."""
from audit import *
from screen import wing,pod,fits
def blend(values,x,y):
 return (1-y)*((1-x)*values[0]+x*values[1])+y*((1-x)*values[2]+x*values[3])
def iterate():
 pairs=[[read(n,a) for a in [7,11]] for n in names]
 matched=[match(*pair) for pair in pairs]
 if not all(r['bracketed'] for r in matched):
  raise ValueError('Outside lift bracket')
 stable=all(r['stable_pair'] for r in matched)
 anchors=list(csv.DictReader(open('shortlist.csv')))
 # Differences only. No use of absolute first-order drag to predict endurance.
 prior=np.array([float(r['partial_N']) for r in anchors])
 runs=[]
 for key in ['drag_N','previous_drag_N']:
  f=np.array([m[key] for m in matched])
  runs.append((f-f[0])-(prior-prior[0]))
 alpha=[m['alpha_deg']-float(r['alpha_deg']) for m,r in zip(matched,anchors)]
 out=[]
 for x in np.linspace(0,1,11):
  params=(103-11*x,81,4-x,137+83*x,167+83*x)
  if not fits(*params,12):continue
  p=pod(*params)
  for y in np.linspace(0,1,9):
   w=wing(190,-2*y)
   delta=w['wing_N']+p['pod_N']-prior[0]
   scenarios=[delta]+[delta+blend(v,x,y) for v in runs]
   out.append(dict(pod_fraction=x,washout_deg=2*y,width_mm=2*params[0],exponent=params[2],nose_mm=params[3],aft_mm=params[4],
      prior_delta_N=delta,CFD_scenario_N=scenarios[1],previous_scenario_N=scenarios[2],
      worst_delta_N=max(scenarios),incidence_guess_deg=w['alpha_deg']+blend(alpha,x,y),
      Cm_guess=blend([m['Cm'] for m in matched],x,y),all_windows_pass=stable))
 out.sort(key=lambda r:r['worst_delta_N'])
 save('rescreen',out)
 print(len(out),out[0])
if __name__=='__main__':iterate()
