from pathlib import Path
import csv, re
import numpy as np
from scipy.optimize import brentq
Q=47.78676
weight=37.33
def save(file,rows):
 if not rows:return
 with open(file+'.csv','w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=rows[0])
  w.writeheader();w.writerows(rows)
def measure(d):
 log=(d/'forces.log').read_text()
 if not re.search('^End',log,re.M):return
 chk=(d/'check.log').read_text()
 assert 'Mesh OK' in chk
 a=np.loadtxt(next(d.glob('postProcessing/loads/*/coefficient.dat')))
 y=a[:,[1,3,5]]*[Q,Q,1]
 D,L,M=y[-20:].mean(0)
 dd,dl,dm=abs(y[-40:-20].mean(0)-[D,L,M])
 cont=float(re.findall('sum local = ([^,]+)',log)[-1])
 resid=float(re.findall('Solving for p, Initial residual = ([^,]+)',log)[-1])
 name=d.name
 match=re.fullmatch('(A07|R50|A06|H60)(M|H|L)?(8|10|12|14|16)',name)
 if not match:return
 label,s,n=match.groups()
 wall=(d/"wall.log").read_text() if (d/"wall.log").exists() else ""
 yplus=re.findall(r"average = (\S+)",wall)
 return dict(case=name,shape=label,grid=int(n),alpha={None:6,'M':9,'H':11,'L':8}[s],
  cells=int(re.search(r'cells:\s+(\d+)',chk)[1]),end=int(a[-1,0]),mean_yplus=yplus[-1] if yplus else "",drag=D,lift=L,Cm=M,
  drift_D_pct=100*dd/D,drift_L_pct=100*dl/L,delta_Cm=dm,local=cont,p_residual=resid,
  stable=dd/D<.01 and dl/L<.01 and dm<.002 and cont<1e-4,
  older_D=y[-40:-20,0].mean(),older_L=y[-40:-20,1].mean(),older_Cm=y[-40:-20,2].mean())
def match(group):
 r=sorted(group,key=lambda p:p['alpha'])
 if not r[0]['lift']<=weight<=r[-1]['lift']:return
 assert all(i['lift']<j['lift'] for i,j in zip(r,r[1:]))
 def point(points,L,D):
  load=[p[L] for p in points]
  if not load[0]<=weight<=load[-1]:return np.nan
  return np.interp(weight,load,[p[D] for p in points])
 def estimate(k):return point(r,'lift',k)
 return dict(shape=r[0]['shape'],grid=r[0]['grid'],angle_count=len(r),angle=estimate('alpha'),drag=estimate('drag'),Cm=estimate('Cm'),
    older_drag=point(r,'older_L','older_D'),two_point_drag=point([r[0],r[-1]],'lift','drag'),stable=all(p['stable'] for p in r))
if __name__=='__main__':
 rows=[];matched=[];controls=[]
 for g in [8,10]:
  for n in ['A06','H60','A07','R50']:
   group=[]
   for k in ['', 'M']:
    d=Path(n+k+str(g))
    if (d/'forces.log').exists() and (r:=measure(d)):group.append(r)
   rows+=group
   if len(group)==2 and (m:=match(group)):
    m['L_over_D']=weight/m['drag']
    m['aero_W']=14*m['drag']
    matched.append(m)
 for n in ['A07','R50']:
  d=Path(n+'L8')
  if (d/'forces.log').exists() and (r:=measure(d)):controls.append(r)
 save('forces',rows);save('matched',matched);save('local',controls)
 for r in rows+controls:print(r['case'],*[round(r[k],5) for k in ['lift','drag','Cm','drift_D_pct','drift_L_pct','delta_Cm']],r['stable'])
