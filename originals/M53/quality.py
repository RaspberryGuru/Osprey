from cmesh import *
for level in [0,1]:
 p,w=grid(level)
 a=np.diff(.5*(p[1:]+p[:-1]),axis=1)
 b=np.diff(.5*(p[:,1:]+p[:,:-1]),axis=0)
 n=lambda x:np.linalg.norm(x,axis=2)
 cos=abs((a*b).sum(2)/n(a)/n(b));skew=np.rad2deg(np.arcsin(cos))
 ar=np.maximum(n(a)/n(b),n(b)/n(a))
 print(level,'ar',ar.max(),'angle',skew.mean(),skew.max(),'severe',sum((skew>70).ravel()))
 for k in range(0,len(skew),6):
    print(k,round(n(b)[k].min(),3),round(n(b)[k].max(),3),int(ar[k].max()),int(skew[k].max()),p[k,skew[k].argmax()].round(1))
