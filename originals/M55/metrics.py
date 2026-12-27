"""One-second histories at constant step, full-span reference scaling."""
from evaluate import *
def history(d,complete=True):
 files=sorted(Path(d).glob('postProcessing/loads/*/coefficient.dat'),key=lambda f:float(f.parent.name))
 arrays=[]
 for f in files:
    lines=[line for line in f.read_text().splitlines() if not line.startswith('#') and len(line.split())==13]
    if lines:arrays.append(np.loadtxt(lines,ndmin=2)[:,[0,1,3,5]])
 a=np.vstack(arrays)
 dt=a[0,0]
 if complete:
    assert np.allclose(a[:,0],np.arange(1,len(a)+1)*dt,atol=1e-11,rtol=0)
    assert np.isclose(a[-1,0],1)
 assert np.isfinite(a).all()
 a[:,1:3]*=qS
 return a
def stats_time(d):
 p=Path(d);s=(p/'forces.log').read_text()
 assert '\nEnd' in s
 a=history(d)
 dt=a[0,0]
 w=a[a[:,0]>.6,1:]
 v=w.mean(0);older,newer=np.split(w,2)
 drift=(newer.mean(0)-older.mean(0))/np.r_[abs(v[:2])/100,1.]
 pair=w[1::2]-w[::2]
 phase=pair.mean(0);rms=np.sqrt(np.mean(pair**2,axis=0))
 blocks=np.array_split(w,8);spread=np.ptp([b.mean(0) for b in blocks],axis=0)
 cout=np.array(re.findall(r'Courant Number mean: (\S+) max: (\S+)',s),float)
 local=tail(r'sum local = ([^,]+)',s)
 prior=p/'before-restart/forces.log'
 if prior.exists():
    old=np.array(re.findall(r'Courant Number mean: (\S+) max: (\S+)',prior.read_text()),float)
    cout=np.vstack((old[1:1+int(round(.6/dt))],cout[1:]))
 assert len(cout) in (len(a),len(a)+1);cout=cout[-len(a):]
 driftOK=np.all(abs(drift)<[1,1,.002])
 oddOK=np.all(abs(phase)<np.r_[abs(v[:2])*.02,.004]) and np.all(rms<np.r_[abs(v[:2])*.20,.05])
 return dict(case=d,dt_ms=1000*dt,n=len(a),D=v[0],L=v[1],Cm=v[2],drift_D_pct=drift[0],drift_L_pct=drift[1],drift_Cm=drift[2],even_odd_D=phase[0],even_odd_L=phase[1],even_odd_Cm=phase[2],rms_pair_L=rms[1],block_D=spread[0],block_L=spread[1],block_Cm=spread[2],meanCo=cout[:,0].mean(),maxCo=cout[:,1].max(),last_local=local,window_pass=bool(driftOK and oddOK and local<1e-4))
def save(rows,filename):
 with open(filename,'w') as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def delta(a,b):
 return (b-a)/np.r_[abs(a[:2])/100,1.]
def gate(a,b):
 return np.all(np.abs(delta(a,b))<[2,3,.01])
def vec(r):return np.array([r[k] for k in ('D','L','Cm')])
def compare(r,t):
 x=delta(vec(r),vec(t))
 return dict(first=r['case'],second=t['case'],delta_D_pct=x[0],delta_L_pct=x[1],delta_Cm=x[2],pair_pass=bool(gate(vec(r),vec(t)) and r['window_pass'] and t['window_pass']))
if __name__=='__main__':
 rows=[stats_time(d) for d in sys.argv[1:]]
 save(rows,'transients.csv')
 for r in rows:print(r['case'],vec(r),r['window_pass'])
 for a,b in zip(rows,rows[1:]):print(compare(a,b))
