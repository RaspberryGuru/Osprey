import numpy as np,csv
from scipy.optimize import root
from scipy.interpolate import RegularGridInterpolator
R=np.array([170000,210000,250000])
grid=np.arange(-3,10.1,.5)
tables=[]
for r in R:
 a=np.loadtxt(f'polar{r}.dat',skiprows=12)
 assert np.isfinite(a).all() and a[:,0].min()<=-2 and a[:,0].max()>=9
 tables.append([np.interp(grid,a[:,0],a[:,i]) for i in (1,2)])
lift,drag=[RegularGridInterpolator((R,grid),t,bounds_error=False,fill_value=None) for t in np.array(tables).transpose(1,0,2)]
with open('reference.csv','w') as f:
 w=csv.writer(f); w.writerow(['alpha','N','CL','CDi','CDp','CD','min_effective_deg','max_effective_deg'])
 for N in [12,24,48]:
  theta=np.arange(1,N+1)*np.pi/(2*N);y=np.cos(theta);c=.26-.07*y;n=np.arange(1,2*N,2);s=np.sin(theta[:,None]*n)
  re=c*14/1.51e-5
  for alpha in [2,4,6,8]:
   def aoa(A):return alpha-np.rad2deg((s@(A*n))/np.sin(theta))
   def fun(A):return (s@A)*7.2/c-lift((re,aoa(A)))
   initial=np.zeros(N);initial[0]=(alpha+2)*.08/(np.pi*8)
   sol=root(fun,initial);assert max(abs(fun(sol.x)))<1e-6
   A=sol.x;angles=aoa(A)
   CDp=np.trapezoid(np.r_[0,(c*drag((re,angles))*np.sin(theta))],np.r_[0,theta])/.225
   CL=np.pi*8*A[0];CDi=np.pi*8*sum(n*A*A)
   w.writerow([alpha,N,CL,CDi,CDp,CDp+CDi,min(angles),max(angles)])
   if alpha==6:print(N,CL,CDp+CDi,min(angles),max(angles))
