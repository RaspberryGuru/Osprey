import numpy as np,zipfile,json,sys,io,csv
from pathlib import Path
base=Path(__file__).parent
with zipfile.ZipFile(sys.argv[1]) as z:
 assert z.testzip() is None
 meta=json.loads(z.read("report.json"))
 hist={name:np.loadtxt(io.BytesIO(z.read(name+'.csv')),delimiter=',',skiprows=1) for name in ['baseline','half_dt','grid6']}
assert meta['ledger']['sessions'][-1]['finalized']
lines=[]
for name,h in hist.items():
 r=meta['cases'][name]
 n=r['steps'];assert h.shape==(n,4) and np.isfinite(h).all()
 t=h[:,0];v=h[:,1:];step=np.arange(1,n+1)
 np.testing.assert_allclose(t,step/n,rtol=1e-14)
 print(name,n)
 tail=t>.6
 w1=v[tail&(t<=.8)].mean(0);w2=v[t>.8].mean(0)
 mean=v[tail].mean(0);drift=abs(w2-w1)
 odd=v[tail&(step%2==1)].mean(0);even=v[tail&(step%2==0)].mean(0)
 stride=v[tail&((step%16==0)|(step==n))].mean(0)
 for label,a in dict(mean=mean,window1=w1,window2=w2,drift=drift,odd=odd,even=even,stride16=stride).items():
  np.testing.assert_allclose(a,r[label],atol=1e-10,rtol=0)
 start=np.where(tail)[0][0]
 start+=start%2
 pair=v[start:n//2*2].reshape(-1,2,3)
 clean=pair.mean(axis=1)
 delta=pair[:,0]-pair[:,1]
 rms=np.sqrt(np.mean(delta**2,axis=0))
 print('odd-even difference',odd-even,'paired rms',rms,'pair mean offset',clean.mean(0)-mean,'raw sigma',v[tail].std(0),'paired sigma',clean.std(0))
 print('ref pct, drifts',100*(mean[:2]/r['reference'][:2]-1),drift[:2]/mean[:2]*100)
 for edge in np.arange(1,11):
  group=v[(t>(edge-1)/10)&(t<=edge/10)]
  a=group[:len(group)//2*2].reshape(-1,2,3)
  print(edge/10,'mean',group.mean(0).round(3),'rms',np.sqrt(np.mean(np.diff(a,axis=1)**2,axis=(0,1))).round(3))
 for i in range(3):
  sig=v[tail,i]-mean[i]
  amps=abs(np.fft.rfft(sig))**2
  freqs=np.fft.rfftfreq(len(sig),1/n)
  amps[1:(-1 if len(sig)%2==0 else None)]*=2
  top=amps[freqs>.45*n].sum()/amps.sum()
  print('variance in top tenth of spectrum',top,'peak',freqs[amps.argmax()])
  lines.append([name,r['columns'][i],n,r['dt_us'],mean[i],w1[i],w2[i],drift[i],r['limit'][i],r['reference'][i],odd[i],even[i],stride[i],clean.mean(0)[i],rms[i],v[tail,i].std(),clean[:,i].std(),top])
with (base/'metrics.csv').open('w') as f:
 w=csv.writer(f);w.writerow('case,signal,steps,dt_us,mean,window1,window2,absolute_drift,drift_limit,OpenFOAM,odd,even,stride16,complete_pair_mean,rms_odd_even_gap,sd_per_step,sd_pair_average,variance_fraction_above_0.9_Nyquist'.split(','));w.writerows(lines)
print('total CU',sum(meta['ledger']['spent'].values())+meta['ledger']['adjustment'])
# All possible offsets for uniform decimation, without appending an extra last sample.
with (base/'sampling.csv').open('w') as f:
 w=csv.writer(f)
 w.writerow(['case','interval_steps','offset_from_first_tail_sample','samples','D_N','L_N','Cm'])
 for k,h in hist.items():
  v=h[h[:,0]>.6,1:]
  for stride in [1,2,15,16,17]:
   for i in range(stride):
    q=v[i::stride];w.writerow([k,stride,i,len(q),*q.mean(0)])
# Compare only the matched time grids. Use paired differences within each interval.
with (base/'windows.csv').open('w') as f:
 w=csv.writer(f);w.writerow(['case','end_s','pairs','D_mean_N','L_mean_N','Cm_mean','D_pair_rms_N','L_pair_rms_N','Cm_pair_rms'])
 for k in ['half_dt','grid6']:
  h=hist[k]
  p=h.reshape(-1,2,4)
  for j in range(20):
   q=p[(p[:,0,0]>j/20)&(p[:,1,0]<=(j+1)/20),:,1:]
   w.writerow([k,(j+1)/20,len(q),*q.mean(axis=(0,1)),*np.sqrt(((q[:,0]-q[:,1])**2).mean(0))])
