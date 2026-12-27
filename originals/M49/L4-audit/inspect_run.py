import re,zipfile,json,csv,io,sys
import numpy as np
from pathlib import Path
base=Path(__file__).resolve().parent
with zipfile.ZipFile(sys.argv[1]) as z:
 assert z.testzip() is None
 summary=list(csv.DictReader(io.StringIO(z.read("summary.csv").decode())))
 experiment=json.loads(z.read("experiment.json"))
 print(experiment['id'])
 assert experiment['id']=='bd98bc8f9f1fa70505a85431cc19e7c07462dc3b76019ca9e1d73a2da60d9ece'
 src=z.read("review.html").decode()
 budget=json.loads(z.read("budget.json"))
 refs=json.loads((base.parent/'controls.json').read_text())
 assert all(experiment['designs'][n]==r for n,r in refs.items())
 plots=re.findall(r'(Drag|Lift) · ([-.0-9]+) to ([-.0-9]+) N</text><polyline points=\'([0-9., ]+)\'',src)
 assert len(plots)==4
traces={}
for i,r in enumerate(summary):
 k=r['case'].split('_')[0]
 print(r['case'])
 a=np.radians(float(r['angle_deg']))
 d,l=float(r['D_N']),float(r['L_N'])
 corr=float(r['Cm'])+.052*(d*np.cos(a)-l*np.sin(a))/(47.78676*.226815)
 print('Cm',corr, 'diff', corr-refs[k]['Cm'])
 print('drift ratios',float(r['D_drift_N'])/d,float(r['L_drift_N'])/l)
 cols=[]
 for j in range(2):
  m,lo,hi,xy=plots[2*i+j]
  x,y=np.array([v.split(',') for v in xy.split()],float).T
  t=(x-24-j*450)/400
  vals=float(lo)+(137-y)/90*(float(hi)-float(lo))
  print(m,lo,hi,len(x),t[0],t[-1])
  steps=np.r_[np.arange(16,31820,32),31819]
  steps=steps[steps/31819>=.05]
  assert np.max(abs(t-steps/31819))<=.000126
  t=steps/31819
  cols.append(vals)
 h=np.array([t,*cols]).T
 traces[k]=h
 print('t   mean D,L   sd D,L')
 for e in np.arange(1,11)/10:
  b=h[(t>(e-.1))&(t<=e),1:]
  print(e,b.mean(0).round(3),b.std(0).round(2))
 for start in [.6,.8]:
  b=h[t>start,1:]
  print(start,b.mean(0),b.std(0),b.min(0),b.max(0))
 for j in [1,2]:
  y=h[t>.6,j]; p=abs(np.fft.rfft((y-y.mean())*np.hanning(len(y))))**2
  f=np.fft.rfftfreq(len(y),32/31819)
  print([(round(float(f[a]),1),round(float(p[a]/p.sum()),3)) for a in p.argsort()[::-1][:5]])
# Only directions are inferred from the plotted subset. Reconstruct individual
# window means from the absolute drift and weighted total in the original CSV.
with (base/'drift.csv').open('w') as fo:
 out=csv.writer(fo)
 out.writerow(['case','signal','mean_N','reference_N','reference_error_pct','absolute_drift_N','drift_pct','drift_limit_pct','drift_pass','inferred_mean_0.6_0.8_N','inferred_mean_0.8_1_N','estimated_mean_Cm_z_minus_52mm','pitch_drift'])
 for r in summary:
  k=r['case'].split('_')[0]
  h=traces[k];t=h[:,0];a=np.radians(float(r['angle_deg']))
  corr=float(r['Cm'])+.052*(float(r['D_N'])*np.cos(a)-float(r['L_N'])*np.sin(a))/(47.78676*.226815)
  for j,s in enumerate(['D','L'],1):
   avg=float(r[s+'_N']);dr=float(r[s+'_drift_N'])
   early=h[(t>.6)&(t<=.8),j].mean();late=h[t>.8,j].mean()
   assert abs(h[t>.6,j].mean()-avg)<.01
   delta=np.sign(late-early)*dr
   e=avg-399/796*delta; l=avg+397/796*delta
   assert max(abs(e-early),abs(l-late))<.05
   print(k,s,'means',round(e,4),round(l,4))
   out.writerow([k,s,avg,refs[k][s],100*(avg/refs[k][s]-1),dr,100*dr/avg,5,dr<.05*avg,e,l,corr,'unavailable'])
np.savetxt(base/'plot-samples.csv',np.column_stack((traces['A07'],traces['C2'][:,1:])),fmt='%.7f',delimiter=',',header='time_s,A07_drag_approx_N,A07_lift_approx_N,C2_drag_approx_N,C2_lift_approx_N',comments='')
