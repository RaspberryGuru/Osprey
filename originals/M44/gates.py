import csv
from assess import save
F={r['case']:r for r in csv.DictReader(open('forces.csv'))}
assert len(F)==18
output=[]
for name in ('Round','Both','Linear'):
 rows=[F[name+'Nine'+str(n)] for n in ((8,10,12) if name=="Linear" else (8,10,12,14,16))]
 m,f=rows[-2:]
 diff=100*abs(float(m['drag'])/float(f['drag'])-1)
 stable=all(r['stable']=='True' for r in rows)
 output.append(dict(method=name,stable_all=stable,drag_change_pct=diff,under_two=diff<2,
  pass_screen=stable and diff<2))
save('gates',output)
for m in output:print(m)
for n in (8,10,12,14,16):
 a,b=[F[k+'Nine'+str(n)] for k in ('Round','Both')]
 print(n,round(100*(1-float(b['drag'])/float(a['drag'])),3),'% raw change, lift mismatch',round(float(a['lift'])-float(b['lift']),3))
