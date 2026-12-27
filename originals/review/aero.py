from mass import *
import aerosandbox as ab, csv,json
from scipy.optimize import minimize
from scipy.interpolate import RectBivariateSpline
from itertools import product
def save(name,rows):
 with open(name+'.csv','w') as f:
  w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
rho=1.204
polars={};rows=[]
for name in ['naca2412','naca4412','sd7037','e205','mh32']:
 foil=ab.Airfoil(name)
 curves=[]
 for re in [130000,180000,230000,280000,330000]:
  alpha=np.linspace(-6,14,81)
  p=foil.get_aero_from_neuralfoil(alpha=alpha,Re=re,n_crit=5,model_size='small')
  cl=p['CL']; k=np.argmax(cl)+1
  curves.append([np.interp(np.arange(.2,1.21,.05),cl[:k],p[key][:k]) for key in ['CD','CM','analysis_confidence']])
  for i,t in enumerate(alpha):
   rows.append(dict(foil=name,Re=re,alpha=t,**{key:p[key][i] for key in ['CL','CD','CM','analysis_confidence']}))
 polars[name]=[RectBivariateSpline(np.arange(13,34,5),np.arange(.2,1.21,.05),z) for z in np.array(curves).transpose(1,0,2)]
 print(name,foil.max_thickness(),np.array(curves)[2,:,10])
save('polars',rows)
def calc(x,name,tilt=False,vt=False,push=False,station=475,bank=0):
 b,S,t,v=x
 root=2*S/b/(1+t);mac=2*root/3*(1+t+t*t)/(1+t);ac=root/4
 a=items(S,b,station,-95)
 if tilt:a.append(('aft tilt',65,530,0,0))
 if vt:a.append(('servo credit',-15,797,0,0))
 if push:a=[(n,m,330 if n=='tilt_drive' else xx,y,z) for n,m,xx,y,z in a]
 m,g=cg(a);g=g[0]/1000
 q=.5*rho*v*v;W=m*.00981/np.cos(np.deg2rad(bank));re=v*mac/1.51e-5
 cd,cm,conf=[float(f.ev(re/1e4,W/q/S)) for f in polars[name]]
 arm=.775-ac
 Lt=(W*(g-ac)+cm*q*S*mac)/arm
 CL=(W-Lt)/q/S
 AR=b*b/S
 e=.86-.35*(t-.55)**2
 D=q*(S*(cd+.004+CL**2/(np.pi*e*AR))+.011+(.0005 if tilt else .002)+Lt**2/(q*q*np.pi*.8*.63**2))
 power=D*v/.67
 np_x=ac+.9*.62*.75*.063/S*arm-.04*mac
 return dict(span=b,area=S,taper=t,speed=v,root=root,MAC=mac,kg=m/1000,cg=g,neutral=np_x,SM=(np_x-g)/mac,Re=re,CL=CL,tail_N=Lt,LD=W/D,W=power,confidence=conf,rear_fraction=(g-(.30 if push else -.12))/(.53-(.30 if push else -.12)))
hist=[];best=[]
for n in polars:
 for j,start in enumerate([[1.72,.4,.7,16],[1.8,.45,.65,15],[1.68,.36,.8,18]]):
  def log(x):hist.append(dict(foil=n,start=j,**calc(x,n)))
  res=minimize(lambda x:calc(x,n)['W'],start,method='SLSQP',bounds=[(1.65,1.8),(.36,.45),(.6,.85),(13,19)],constraints={'type':'ineq','fun':lambda x:[.95-calc(x,n,bank=30)['CL'],calc(x,n)['SM']-.08,.15-calc(x,n)['SM'],calc(x,n)['root']*x[2]-.17]},callback=log)
  best.append(dict(foil=n,start=j,success=res.success,**calc(res.x,n)))
save('history',hist);save('best',best)
for r in best[::3]:print(r['foil'],r['success'],*[round(r[k],4) for k in ['span','area','taper','speed','SM','W']])
x=[1.8,.405,19/26,14];n='naca2412'
layouts=[]
for letter,(p,h,u) in zip('ABCDEFGH',product([False,True],repeat=3)):
 for station in [475,605,740]:
  for v in [13,14,15,16,17,18]:
   r=calc(x[:3]+[v],n,h,u,p,station)
   layouts.append(dict(layout=letter,station=station,hover=r['rear_fraction']>0,**r))
   if v==14 and station==475:print(letter,*[round(r[k],4) for k in ['kg','cg','SM','W','rear_fraction']])
save('layouts',layouts)
print(calc(x,n),calc(x,n,bank=30))
# CG/inertia and linear derivative sensitivity
a=items(batt=-95);mass,G=cg(a)
save('components',[dict(name=k,g=m,x=X,y=Y,z=Z) for k,m,X,Y,Z in a])
I=sum(m/1000*((d@d)*np.eye(3)-np.outer(d,d)) for _,m,*xyz in a for d in [(np.array(xyz)-G)/1000])
print('inertia',I)
np.savetxt('inertia.csv',I,delimiter=',')
# Prandtl symmetric lifting line with linear section slope
span=[]
for N,tw,v,bank in product([12,24],[0,-1,-2],[13,14,16],[0,30]):
 theta=np.arange(1,N+1)*np.pi/(2*N)
 eta=np.cos(theta);c=.26-.07*eta;ns=np.arange(1,2*N,2)
 sn=np.sin(theta[:,None]*ns)
 mat=sn*(7.2/(2*np.pi*c[:,None])+ns/np.sin(theta[:,None]))
 unit=np.linalg.solve(mat,np.ones(N));wash=np.linalg.solve(mat,np.radians(tw)*eta)
 target=calc([*x[:3],v],n,bank=bank)['CL']
 coef=wash+unit*((target/(np.pi*8)-wash[0])/unit[0])
 local=7.2*(sn@coef)/c
 span.append(dict(N=N,twist=tw,v=v,bank=bank,e=coef[0]**2/(ns@coef**2),maxCL=max(local),at_fraction=eta[local.argmax()],outerCL=max(local[eta>.8])))
save('span',span)
print(span[14])
modes=[]
for battery,downwash,dihedral in product([-115,-95,-75],[.25,.38,.5],[-.06,-.01,.02]):
 M,g=cg(items(batt=battery));M/=1000
 U=14;Q=.5*rho*U**2*.405;L=M*9.81/Q;C=.226815
 sm=(.065+.9*(1-downwash)*.75*.063/.405*.71-.04*C-g[0]/1000)/C
 # dimensionless speed perturbation, alpha, pitch rate, pitch attitude
 F=Q/(M*U);K=Q*C/I[1,1]
 lon=[[-.14*F,(L-.32)*F,0,-9.81/U],[-2*L*F,-5*F,1,0],[0,-5*sm*K,-8*C/(2*U)*K,0],[0,0,1,0]]
 # beta,p,r,bank
 B=1.8/(2*U);P=Q*1.8/I[0,0];R=Q*1.8/I[2,2]
 lat=[[-.32*F,0,-1,9.81/U],[dihedral*P,-.48*P*B,.15*P*B,0],[.045*R,-.045*R*B,-.10*R*B,0],[0,1,0,0]]
 for axis,A in [('long',lon),('lat',lat)]:
  for z in np.linalg.eigvals(A):
   modes.append(dict(pack=battery,downwash=downwash,Clbeta=dihedral,SM=sm,axis=axis,real=z.real,imag=z.imag,damping=-z.real/abs(z)))
save('modes',modes)
print('SM range',min(i['SM'] for i in modes),max(i['SM'] for i in modes))
print([(i['Clbeta'],round(i['real'],3)) for i in modes[:24] if i['axis']=='lat'])
# Support-plane bounds for the A01 forward pair, excluding rotating shaft and hub
sweep=[]
for deg in range(91):
 a=np.radians(deg)
 sweep.append(dict(deg_from_cruise=deg,wing_mm=110+120*np.cos(a)+5*np.sin(a),arm_mm=110-14*np.cos(a)-3*np.sin(a),pivot_mm=90,ground_mm=217+110*np.sin(a)-127*np.cos(a),boom_span_mm=475-315-127-13))
save('sweep',sweep)
assert min(min(list(row.values())[1:]) for row in sweep)>0
# Reference field circuit, level turns, no wind
circuits=[]
for speed in [13,14,15,16,17,18]:
 for deg in [0,30]:
  r=calc([*x[:3],speed],n,bank=deg)
  if not deg:straight=r['W']
 turn_share=2*np.pi*40/(400+2*np.pi*40)
 bank=np.rad2deg(np.arctan(speed**2/(40*9.81)))
 turn=calc([*x[:3],speed],n,bank=bank)
 mean=(1-turn_share)*straight+turn_share*turn['W']
 energy=mean*.95+40+1100/60
 circuits.append(dict(v=speed,bank=bank,mean_W=mean,turn_CL=turn['CL'],mission_Wh=energy,margin_Wh=153.52-energy,margin_at_50pct_eff=153.52-energy-mean*.95*(.67/.5-1)))
save('circuits',circuits)
