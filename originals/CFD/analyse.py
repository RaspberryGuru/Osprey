import csv,numpy as np
from pathlib import Path
from zones import integrate
from inspect_results import cases,rows
index={r['case']:r for r in rows}
with open('zones.csv','w') as f:
 for i,(n,r) in enumerate(zip(cases,rows)):
  z=integrate(n,r['alpha'])
  if i==0:w=csv.DictWriter(f,fieldnames=['case']+list(z));w.writeheader()
  w.writerow(dict(case=r['case'],**z))
with open('quality.csv','w') as f:
 w=csv.writer(f);w.writerow(['case','fractional_drag_change','fractional_lift_change','absolute_pitch_change','continuity','windows_pass','pressure_residual','std_CD','std_CL'])
 for r in rows:
  cd=r['delta_CD']/r['CD'];cl=r['delta_CL']/r['CL'];cm=r['delta_Cm'];e=r['continuity']
  w.writerow([r['case'],cd,cl,cm,e,cd<.01 and cl<.01 and cm<.002 and e<1e-4,r['p_initial'],r['std_CD'],r['std_CL']])
with open('matched.csv','w') as f:
 w=csv.writer(f);w.writerow(['configuration','target_lift_N','incidence_deg','drag_N','pitch_Cm','shaft_to_air_W','electric_at_assumed_67pct_W'])
 for k in ['BV24','FV24']:
  a,b=index[k],index[k+'_8deg']
  for L in [34,35,36,37,3.805*9.81,38,39]:
   u=(L-a['lift_N'])/(b['lift_N']-a['lift_N'])
   if not 0<=u<=1:continue
   d=a['drag_N']*(1-u)+b['drag_N']*u
   w.writerow([k,L,6+2*u,d,a['Cm']*(1-u)+b['Cm']*u,14*d,14*d/.67])
