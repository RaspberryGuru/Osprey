from pathlib import Path
from scipy.stats import qmc
from scipy.cluster.vq import kmeans2
import numpy as np, json,time,csv
from shapes import shifts
from setup import prepare
from clearance import minimum
from scipy.interpolate import RegularGridInterpolator
SEED=4708
weight=37.33
b=1.8;q=.5*1.204*14**2
rs=np.array([170000,210000,250000])
tabs=[np.loadtxt('polar%d.dat'%r,skiprows=12) for r in rs]
angles=np.array(sorted(set.intersection(*(set(t[:,0]) for t in tabs))))
def polar(i):
 return RegularGridInterpolator((rs,angles),np.array([np.interp(angles,t[:,0],t[:,i]) for t in tabs]),bounds_error=False,fill_value=None)
cl,cd=polar(1),polar(2)
bounds=np.array([[-9.,16.],[-3.,17.],[-1.2,1.6],[-1.4,2.4]])
cols=['chord_670_pct','chord_900_pct','washout_670_deg','washout_900_deg']
def evaluate(P,N=16):
 # Symmetric lifting line at fixed load. Reuse influence and Fourier basis across candidates.
 theta=np.arange(1,N+1)*np.pi/(2*N); y=.9*np.cos(theta)
 n=np.arange(1,2*N,2);s=np.sin(theta[:,None]*n)
 dc,tw=shifts(y,P)
 c=(.26-.07*y/.9)*(1+dc)
 wash=2*y/.9+tw
 re=c*14/1.51e-5
 induced=np.rad2deg(s*n/np.sin(theta)[:,None])
 K=4*b*s[None,:,:]/c[:,:,None]
 A=np.zeros_like(c);A[:,0]=weight/(q*np.pi*b*b)
 alpha=np.full((len(P),1),7.)
 # Newton iteration on effective angle and local XFOIL lift including polar slope.
 for _ in range(9):
  eff=alpha-wash-A@induced.T
  lift=cl((re,eff));err=np.einsum('bij,bj->bi',K,A)-lift
  slope=(cl((re,eff+.001))-cl((re,eff-.001)))/.002
  jac=K+induced[None,:,:]*slope[:,:,None];jac[:,:,0]=-slope
  dx=np.linalg.solve(jac,err[:,:,None])[:,:,0]
  alpha-=dx[:,:1];A[:,1:]-=dx[:,1:]
  if np.max(abs(err))<1e-7:break
 eff=alpha-wash-A@induced.T
 residual=abs(np.einsum('bij,bj->bi',K,A)-cl((re,eff))).max(1)
 di=q*np.pi*b*b*((A*A)@n)
 dp=q*b*np.trapezoid(np.column_stack([np.zeros(len(P)),c*cd((re,eff))*np.sin(theta)]),np.r_[0,theta],axis=1)
 ok=(residual<1e-6)&(eff.min(1)>=angles.min())&(eff.max(1)<=angles.max())&(re.min(1)>=rs[0])&(re.max(1)<=rs[-1])
 return np.column_stack([alpha[:,0],di,dp,di+dp,eff.max(1),re.min(1),re.max(1),residual,ok])
def features(P):
 dc,tw=shifts(np.linspace(.52,.9,22),P)
 return np.hstack((dc/.1,tw/1.5))
def save(path,header,rows):
 with open(path,'w',newline='') as f:
  w=csv.writer(f);w.writerow(header);w.writerows(rows)
def generation(P,filename,k=3):
 H=evaluate(P)
 F=features(P)
 ok=H[:,-1]==1
 centers,idx=kmeans2(F[ok],k,iter=50,minit='++',seed=SEED)
 labels=np.full(len(H),-1);labels[ok]=idx
 gaps=minimum(P)
 feasible=ok&(np.min(gaps,axis=1)>=.5)
 print('eligible',feasible.sum(),'eligible per cluster',np.bincount(labels[feasible]))
 hdr=['index','cluster']+cols+['alpha','induced_N','profile_N','wing_N','peak_effective_deg','Re_min','Re_max','residual','valid','main_mm','secondary_mm','eligible']
 save(filename,hdr,([i,labels[i],*p,*h,*gaps[i],int(feasible[i])] for i,(p,h) in enumerate(zip(P,H))))
 winners=[int(np.argmin(np.where((labels==i)&feasible,H[:,3],np.inf))) for i in range(k)]
 print('population',len(P),'valid',ok.sum(),'sizes',np.bincount(idx),'best rows',winners)
 return winners,H,labels
if __name__=='__main__':
 start=time.perf_counter()
 P=qmc.scale(qmc.Sobol(4,scramble=True,seed=SEED).random_base2(13),*bounds.T)
 w,H,l=generation(P,'generation1.csv')
 base=evaluate(np.zeros((1,4)))[0]
 print('A07',base,'screen seconds',time.perf_counter()-start)
 candidates={}
 for k,i in enumerate(w):
  name='C'+str(k+1)
  a=8+H[i,0]-base[0]
  candidates[name]=dict(index=i,p=P[i].tolist(),predicted_dD=H[i,3]-base[3],angle=a)
  print(name,candidates[name],evaluate(P[i:i+1],24)[0])
 Path('selection.json').write_text(json.dumps(candidates,indent=2))
 for n,c in candidates.items():
  if n!="C3":prepare(n,c["angle"],c["p"])
