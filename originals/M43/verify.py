from audit import *
out=list(csv.DictReader(open('rescreen.csv')))
assert len(out)==99
matched=list(csv.DictReader(open('matched.csv')))
for i,(x,y) in enumerate([(0,0),(1,0),(0,2),(1,2)]):
 r=next(r for r in out if float(r['pod_fraction'])==x and float(r['washout_deg'])==y)
 for k,v in [('drag_N','CFD_scenario_N'),('previous_drag_N','previous_scenario_N')]:
  assert abs(float(matched[i][k])-float(matched[0][k])-float(r[v]))<1e-7
 assert abs(float(matched[i]['alpha_deg'])-float(r['incidence_guess_deg']))<1e-7
print('Corner residuals and incidence verified')
