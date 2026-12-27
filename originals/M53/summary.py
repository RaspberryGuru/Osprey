from pathlib import Path
import numpy as np, re,csv
def save(out,data):
    with open(out,'w') as f:
        w=csv.DictWriter(f,fieldnames=list(data[0]));w.writeheader();w.writerows(data)
rows=[]
for f in sorted(Path('raw').glob('*.npy')):
    p=f.stem.split('_');dx=float(p[0])
    t,d,l,m=np.load(f).T;end=round(t[-1]);r=t>end/2
    a=l[(t>end/2)&(t<=end*.75)].mean();b=l[t>end*.75].mean()
    gap=l[r][:r.sum()//2*2].reshape(-1,2)
    rows.append(dict(case=f.stem,dx_mm=dx,geometry='native' if 'native' in p[1] else 'smoothed' if 'smooth' in p[1] else 'STL',transits=end,
        CD=d[r].mean(),CL=l[r].mean(),early=a,late=b,drift_pct=100*abs(a-b)/abs(l[r].mean()),avg_mass_defect=m[r].mean(),RMS_pair_gap=np.sqrt(np.mean(np.diff(gap,axis=1)**2))))
    print(f.stem,'CD, CL, early, late, drift %, RMS flip',np.round(list(rows[-1].values())[4:9]+[rows[-1]['RMS_pair_gap']],5))
save('sections.csv',rows)
def read(f,n=1):
    buf=f.read_bytes();m=re.search(rb'\n(\d+)\n\(',buf)
    return np.frombuffer(buf,dtype='<f8',count=n*int(m[1]),offset=m.end()).reshape(-1,n)
def getwall(case):
    p=np.load(case/'grid.npy')
    delta=np.diff(p[0],axis=0)
    ds=np.linalg.norm(delta,axis=1)
    # Body edges come in path order between two wake segments
    w=int(re.search('wake (\\d+)',case.with_suffix('.mesh.log').read_text())[1])
    a=(p[0,:-1]+p[0,1:])[w:-w]*.5
    h=.5*(p[1,:-1]+p[1,1:])[w:-w]-a
    dy=np.abs((h[:,0]*delta[w:-w,1]-h[:,1]*delta[w:-w,0])/ds[w:-w])
    cp=read(case/'600/p')[:len(ds),0][w:-w]/98
    n=delta[w:-w][:,[1,0]]*np.array([-1,1])
    flow=np.deg2rad(8);force=-(cp[:,None]*n).sum(0)/(260-70*600/900)
    print('force from p',force@[np.cos(flow),np.sin(flow)],force@[-np.sin(flow),np.cos(flow)])
    return a,cp,dy,ds[w:-w],p
cases=['C0','Wall0','Wall3','Wall2','Wall1','Order']
r=[]
for name in cases:
    d=Path(name)
    if not (d/'600/p').exists() or not (d/'yplus').exists():continue
    a,cp,dy,ds,p=getwall(d)
    raw=np.loadtxt(d/'postProcessing/loads/0/coefficient.dat')
    y=next((d/'postProcessing/yPlus').glob('*/yPlus.dat')).read_text().strip().splitlines()[-1].split()
    l=raw[:,3]
    print(name,'yplus',y,'steps',len(l),'CL,CD',l[-50:].mean(),raw[-50:,1].mean(),'drift %',100*abs(l[-100:-50].mean()/l[-50:].mean()-1))
    r.append(dict(case=name,cells=(p.shape[0]-1)*(p.shape[1]-1),min_ds=ds.min(),max_ds=ds.max(),min_dy=dy.min(),max_dy=dy.max(),avg_yplus=float(y[-1]),max_yplus=float(y[-2]),CL_551_600=l[-50:].mean(),CD_551_600=raw[-50:,1].mean(),drift_pct=100*abs(l[-100:-50].mean()/l[-50:].mean()-1)))
    np.savetxt(name+'/surface.csv',np.column_stack([a,cp,dy,ds]),delimiter=',',header='x_mm,z_mm,Cp,normal_mm,tangent_mm',comments='')
if r:save('fitted.csv',r)
