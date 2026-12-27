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
 match=re.fullmatch('(Round|Both|Mid|Linear)(Nine|Hi)?(8|10|12|14|16)',name)
 if not match:return
 label,s,n=match.groups()
 wall=(d/"wall.log").read_text() if (d/"wall.log").exists() else ""
 yplus=re.findall(r"average = (\S+)",wall)
 return dict(case=name,shape=label,grid=int(n),alpha={None:9,'Nine':9,'Hi':11}[s],
  cells=int(re.search(r'cells:\s+(\d+)',chk)[1]),end=int(a[-1,0]),mean_yplus=yplus[-1] if yplus else "",drag=D,lift=L,Cm=M,
  drift_D_pct=100*dd/D,drift_L_pct=100*dl/L,delta_Cm=dm,local=cont,p_residual=resid,
  stable=dd/D<.01 and dl/L<.01 and dm<.002 and cont<1e-4,
  older_D=y[-100:-60,0].mean(),older_L=y[-100:-60,1].mean(),older_Cm=y[-100:-60,2].mean())
def audit():
 rows=[]
 for shape in ['Round','Both']:
  for n in (8,10,12):
   d=Path(shape+str(n))
   for prefix in ['extra','']:
    p=Path(prefix)/d
    if (p/'forces.log').exists() and (r:=measure(p)):
     rows.append(r)
     break
 if rows:save('results',rows)
 for r in rows:print(r['case'],r['cells'],r['end'],*[round(float(r[k]),5) for k in ['drag','lift','Cm','delta_Cm','local']],r['stable'])
 comparisons=[]
 for shape in ['Round','Both']:
  a=[x for x in rows if x['shape']==shape]
  for m,f in zip(a,a[1:]):
   D=100*abs(m['drag']/f['drag']-1)
   comparisons.append(dict(shape=shape,coarse=m['grid'],fine=f['grid'],drag_change_pct=D,lift_change_pct=100*abs(m['lift']/f['lift']-1),
     Cm_change=abs(m['Cm']-f['Cm']),both_stable=m['stable'] and f['stable'],under_2pct=D<2))
 save('grids',comparisons)
if __name__=='__main__':audit()
