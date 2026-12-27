"""Analyze both raw histories and cross-check the session ZIP."""
from pathlib import Path
import numpy as np,sys,os,json,csv,zipfile,io
base=Path(__file__).resolve().parent
os.chdir(base.parent);sys.path.insert(0,str(base.parent))
from pilot import key_of,tag,job,condition,summarize,referenced,diagnostic
with zipfile.ZipFile(sys.argv[1]) as z:
 assert z.testzip() is None
 summary=list(csv.DictReader(io.StringIO(z.read("summary.csv").decode())))
 exp=json.loads(z.read('experiment.json'))
 assert exp['id']=='bd98bc8f9f1fa70505a85431cc19e7c07462dc3b76019ca9e1d73a2da60d9ece'
refs=json.loads(Path('controls.json').read_text())
traces=[]; output=[]
for k,file,s in zip(['A07','C2'],sys.argv[2:4],summary,strict=True):
 r=json.loads(Path(file).read_text())
 j=job(k)
 assert s['case']==r['case']==tag(j) and r['name']==k and refs[k]==exp['designs'][k]==r['design']
 assert condition(*j[1:])==(r['steps'],r['speed_lattice'])
 assert key_of([j,refs[k],exp['id'],31819])==r['key']
 h=np.array(r['history'])
 assert np.isfinite(h).all() and h.shape==(1989,4)
 np.testing.assert_allclose(h[:,0],np.r_[np.arange(16,31819,16),31819]/31819,atol=1e-14,rtol=0)
 for q,v in summarize(h).items():assert abs(v-r[q])<1e-11
 for q,col in [('D','D_N'),('L','L_N'),('Cm','Cm'),('driftD','D_drift_N'),('driftL','L_drift_N'),('elapsed_s','seconds')]:
  assert abs(float(s[col])-r[q])<1e-11
 c=referenced(r);diagnostic(c,refs[k])
 z=np.array(c['history']);t=h[:,0]
 traces.append(np.column_stack((z[:,1:],h[:,3])))
 w=z[(t>.6)&(t<=.8),1:];v=z[t>.8,1:]
 assert len(w)==397 and len(v)==399
 late=z[t>.6,1:]
 other=summarize(z[:-1])
 for i,q in enumerate(['D','L','Cm']):
  limit=[.05*c['D'],.05*c['L'],.02][i]
  assert (other['drift'+q] < (.02 if q=='Cm' else .05*other[q]))==(c['drift'+q]<limit)
  output.append([k,q,c[q],refs[k][q],c[q]-refs[k][q],w[:,i].mean(),v[:,i].mean(),late[:,i].std(),c['drift'+q],limit,c['drift'+q]<limit,other[q],other['drift'+q],r[q],r['drift'+q]])
 print(k,'final change / largest preceding change in the last 0.4 s',np.abs(late[-1]-late[-2])/np.max(abs(np.diff(late[:-1],axis=0)),axis=0))
np.savetxt(base/'force-history.csv',np.column_stack([t,*traces]),delimiter=',',header='time_s,A07_drag_N,A07_lift_N,A07_Cm_corrected,A07_Cm_original,C2_drag_N,C2_lift_N,C2_Cm_corrected,C2_Cm_original',comments='',fmt='%.17g')
with (base/'drift.csv').open('w') as f:
 w=csv.writer(f);w.writerow('case,signal,mean,reference,difference,mean_0.6_0.8,mean_0.8_1,std_0.6_1,drift,drift_limit,drift_pass,mean_excluding_final_sample,drift_excluding_final_sample,original_mean,original_drift'.split(','));w.writerows(output)
