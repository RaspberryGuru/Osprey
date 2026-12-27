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
 return dict(case=name,shape=label,grid=int(n),alpha={None:7,'Nine':9,'Hi':11}[s],
  cells=int(re.search(r'cells:\s+(\d+)',chk)[1]),end=int(a[-1,0]),mean_yplus=yplus[-1] if yplus else "",drag=D,lift=L,Cm=M,
  drift_D_pct=100*dd/D,drift_L_pct=100*dl/L,delta_Cm=dm,local=cont,p_residual=resid,
  stable=dd/D<.01 and dl/L<.01 and dm<.002 and cont<1e-4,
  older_D=y[-100:-60,0].mean(),older_L=y[-100:-60,1].mean(),older_Cm=y[-100:-60,2].mean())
def trim(rows):
 # Incremental tail load at 25% stabilizer chord. Nose-up is +y.
 r=sorted(rows,key=lambda x:x['alpha'])
 def interp(a,key):return np.interp(a,[p['alpha'] for p in r],[p[key] for p in r])
 def tail(a):return interp(a,'Cm')*Q*.226815/(.696*np.cos(np.radians(a))+.034*np.sin(np.radians(a)))
 def balance(a):return interp(a,'lift')+tail(a)-weight
 if balance(7)*balance(11)>0:return dict(shape=r[0]['shape'],bracket=False,alpha=None,tail_N=None,unadjusted_drag=None,stable=False)
 a=brentq(balance,7,11)
 return dict(shape=r[0]['shape'],bracket=True,alpha=a,tail_N=tail(a),unadjusted_drag=interp(a,'drag'),stable=all(p['stable'] for p in r))
def assess():
 rows=[r for d in sorted(Path('.').glob('*/forces.log')) if (r:=measure(d.parent))]
 save('initial',rows)
 for i,row in enumerate(rows):
  ext=Path('extended')/row['case']
  if (ext/'forces.log').exists() and (new:=measure(ext)):rows[i]=new
 save('forces',rows)
 comparisons=[];trims=[]
 for shape in ["Round","Both","Linear"]:
  sets=[r for r in rows if r['shape']==shape]
  g=sorted([r for r in sets if r['alpha']==9],key=lambda r:r['grid'])
  for p,r in zip(g,g[1:]):
   comparisons.append(dict(shape=shape,coarse=p['grid'],fine=r['grid'],drag_pct=100*abs(p['drag']/r['drag']-1),
    lift_pct=100*abs(p['lift']/r['lift']-1),Cm_difference=abs(p['Cm']-r['Cm']),stable=p['stable'] and r['stable']))
  angles=[r for r in sets if r['grid']==10]
  if len(angles)==3:trims.append(trim(angles))
 save('grids',comparisons);save('trim',trims)
 print(len(rows),'completed',sum(r['stable'] for r in rows),'stable')
 for r in rows:print(r['case'],*(round(r[k],4) for k in ('drag','lift','Cm','delta_Cm')),r['stable'])
if __name__=='__main__':assess()
