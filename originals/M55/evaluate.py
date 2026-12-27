from pathlib import Path
import numpy as np, re,sys,csv
qS=.5*1.204*14**2*.405
def loads(case):
 p=Path(case)
 a=np.vstack([np.loadtxt(f,ndmin=2)[:,[0,1,3,5]] for f in sorted(p.glob('postProcessing/loads/*/coefficient.dat'),key=lambda x:int(x.parent.name))])
 assert (np.diff(a[:,0])==1).all() and np.isfinite(a).all()
 a[:,1:3]*=qS
 return a
def tail(regex,s):
 return float(re.findall(regex,s)[-1])
def check(case):
 a=loads(case)
 assert len(a)>=40
 p=Path(case);s=(p/'forces.log').read_text()
 assert '\nEnd' in s
 prev=a[-40:-20,1:].mean(0);v=a[-20:,1:].mean(0)
 change=np.abs(prev-v)/np.r_[abs(v[:2])*.01,1.]
 local=tail('sum local = ([^,]+)',s)
 ok=bool((change<[1,1,.002]).all() and local<1e-4)
 return dict(case=case,iterations=len(a),drag_N=v[0],lift_N=v[1],Cm=v[2],LD=v[1]/v[0],dD_pct=change[0],dL_pct=change[1],dCm=change[2],local=local,steady=ok)
def stats(case):
 d=check(case)
 p=Path(case);s=(p/'forces.log').read_text();log=(p/'check.log').read_text()
 w=np.load(p/'wall.npz');centre=w['centre'];area=w['area']
 sizes=np.linalg.norm(area,axis=1)**.5*1000
 x,y,z=centre.T
 F=w['F'];f=F.sum(0)
 pres=qS*np.array([tail(r'\bC'+i+r' +: [^\n]+?pressure: (\S+)',s) for i in 'dl'])
 yp=(p/'yplus.log').read_text()
 d.update(cells=int(tail(r'\bcells:\s+(\d+)',log)),n_faces=len(x),wall_m2=2e-6*np.sum(sizes**2),skew=tail(r'Max skewness = (\S+)',log),nonortho=tail(r'non-orthogonality Max: (\S+)',log),yavg=tail(r'average = (\S+)',yp),ymax=tail(r'max = ([^,]+), average',yp),pressure_D_N=f[0],pressure_L_N=f[1],error_N=max(abs(pres-f)),outboard_L_N=F[y>.51,1].sum(),p_res=tail(r'Solving for p, Initial residual = ([^,]+)',s),ux_res=tail(r'Solving for Ux, Initial residual = ([^,]+)',s))
 for q in (10,50,90):d['size_p%d_mm'%q]=np.percentile(sizes,q)
 for region,mask in [['root',(y<.16)&(x<.35)&(z>-.08)],['LE',(y>.52)&(y<.77)&(x<.03)],['TE',(y>.52)&(y<.77)&(x>.196)],['tip',y>.8],['tail',x>.73]]:
    d[region+'_mm']=np.median(sizes[mask])
 print(d)
 return d
if __name__=='__main__':
 data=[stats(case) for case in sys.argv[1:]]
 with open('runs.csv','w') as f:
    out=csv.DictWriter(f,list(data[0]));out.writeheader();out.writerows(data)
