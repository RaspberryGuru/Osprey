"""Analyse completed cases. Positive deltas mean more drag than B."""
from pathlib import Path
import csv,json,re
import numpy as np
def data(f):
 with open(f) as stream:return list(csv.DictReader(stream))
def save(f,rows):
 with open(f,'w',newline='') as stream:
  w=csv.DictWriter(stream,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
Q=0.5*1.204*14**2*.405
load=37.33
cases={'B':{'angle':8,'p':[0]*4,'predicted_dD':0},**json.loads(Path('selection.json').read_text())}
def slope(grid):
 a,b=[row for row in data('reference.csv') if row['grid']==str(grid)]
 return (float(b['drag'])-float(a['drag']))/(float(b['lift'])-float(a['lift']))
def read(d):
 raw=np.loadtxt(d/'postProcessing/loads/0/coefficient.dat')
 return raw[:,[0,1,3,5]]*[1,Q,Q,1]
def summary(name,kind):
 d=Path(name+kind)
 f=(d/'forces.log').read_text();q=(d/'check.log').read_text()
 assert 'Mesh OK' in q and re.search('^End',f,re.M),d
 a=read(d)
 assert np.isfinite(a).all() and np.allclose(a[:,0],np.arange(1,len(a)+1)*(.002 if kind=='T' else 1))
 assert len(a)=={'T':500,'F':120,'':80}[kind]
 k=100 if kind=='T' else 20
 D,L,C=a[-2*k:,1:].mean(0) if kind=='T' else a[-k:,1:].mean(0)
 diff=a[-k:,1:].mean(0)-a[-2*k:-k,1:].mean(0)
 cont=float(re.findall('sum local = ([^,]+)',f)[-1])
 success=abs(diff[0]/D)<.01 and abs(diff[1]/L)<.01 and abs(diff[2])<.002 and cont<1e-4
 times=re.findall(r'ExecutionTime = (\S+) s  ClockTime = (\S+) s',f)[-1]
 courant=np.array(re.findall(r'Courant Number mean: (\S+) max: (\S+)',f),float)
 alpha=cases[name]['angle']-(.2 if kind=='F' else 0)
 s=slope(10 if kind=='F' else 8)
 return dict(name=name,case=d.name,points=len(a),end=a[-1,0],cells=int(re.search(r'cells:\s+(\d+)',q)[1]),alpha=alpha,
    lift_N=L,drag_N=D,Cm=C,ref_slope=s,adjusted_N=D+s*(load-L),
    drift_D_pct=100*diff[0]/D,drift_L_pct=100*diff[1]/L,drift_Cm=diff[2],local=cont,window_pass=bool(success),
    mean_Co=courant[:,0].mean() if kind=='T' else '',max_Co=courant[:,1].max() if kind=='T' else '',
    cpu_s=float(times[0]),wall_s=float(times[1]))
def analyse():
 results={}
 for step,label in [('T','transient'),('F','fine'),('','initial')]:
  rows=[summary(n,step) for n in cases]
  for r in rows:
   b=rows[0]
   dd=r['drag_N']-b['drag_N'];dl=r['lift_N']-b['lift_N']
   r.update(delta_raw_N=dd,delta_lift_N=dl,delta_adjusted_N=dd-r['ref_slope']*dl,delta_pct=100*(dd-r['ref_slope']*dl)/b['adjusted_N'],delta_slope_016_N=dd-.16*dl,delta_slope_026_N=dd-.26*dl)
  save(label+'.csv',rows)
  results[label]=rows
 # A lift normalization using the same archived slope, with an ideal incremental tail force.
 # The force arm and moment reference are the ones used in M47, not the installed CG.
 controls=[]
 for t,f in zip(results['transient'],results['fine']):
  name=t['name']
  both=[]
  for r in (t,f):
   a=np.deg2rad(r['alpha'])
   tail=Q*.226815*r['Cm']/(.696*np.cos(a)+.034*np.sin(a))
   both.extend([tail,r['adjusted_N']-tail*r['ref_slope']])
  controls.append(dict(name=name,tail_T_N=both[0],drag_T_before_elevator_N=both[1],tail_F_N=both[2],drag_F_before_elevator_N=both[3]))
 save('balance.csv',controls)
 for r in results['transient']+results['fine']:print(r['case'],*(round(r[k],5) for k in ['lift_N','drag_N','adjusted_N','Cm','delta_adjusted_N','delta_pct','drift_D_pct']),r['window_pass'])
 return results
if __name__=='__main__':analyse()
