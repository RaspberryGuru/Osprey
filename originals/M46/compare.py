from audit import *
r=list(csv.DictReader(open('forces.csv')))
def row(shape,angle,grid):
 return next(p for p in r if p['shape']==shape and int(p['alpha'])==angle and int(p['grid'])==grid)
def u(shape,angle,grid,key):return float(row(shape,angle,grid)[key])
# Leave the 9-degree result out when calculating the secant slope in the refined-grid sensitivity test.
def slope(shape):return (u(shape,11,8,'drag')-u(shape,6,8,'drag'))/(u(shape,11,8,'lift')-u(shape,6,8,'lift'))
def interp(shape,grid):
 key=lambda a,k:u(shape,a,grid,k)
 return key(9,'drag')+slope(shape)*(weight-key(9,'lift'))
points=[]
for name in ['A05','H60','A06']:
 for G in [8,10]:
  p=row(name,9,G)
  points.append(dict(shape=name,grid=G,drag_N=p['drag'],lift_N=p['lift'],delta_to_weight_N=weight-float(p['lift']),coarse_slope=slope(name),estimated_drag_N=interp(name,G),stable=p['stable']))
save('sensitivity',points)
for g in [8,10]:print('secant estimate',g,interp('A05',g),interp('A06',g))
# Hold the airframe forces fixed and move the reference point to illustrate moment sensitivity.
sens=[]
for p in r:
 a=np.radians(float(p['alpha']))
 fx=float(p['drag'])*np.cos(a)-float(p['lift'])*np.sin(a)
 for dz in ([0] if p['shape']=='A05' else [0,.03,.06]):
  sens.append(dict(case=p['case'],reference_shift_mm=1000*dz,Cm=float(p['Cm'])-dz*fx/(Q*.226815)))
save('moments',sens)
from scipy.optimize import brentq
balanced=[]
for shape in ['A05','H60','A06']:
 for grid in [8,10]:
  angles=sorted(float(p['alpha']) for p in r if p['shape']==shape and int(p['grid'])==grid)
  def field(a,k):
   return np.interp(a,angles,[u(shape,int(i),grid,k) for i in angles])
  for dz in ([0] if shape=='A05' else [0,.03,.06]):
   def tail(a):
    q=np.radians(a)
    fx=field(a,'drag')*np.cos(q)-field(a,'lift')*np.sin(q)
    return (field(a,'Cm')*Q*.226815-dz*fx)/(.696*np.cos(q)+(.034-dz)*np.sin(q))
   def balance(a):return field(a,'lift')+tail(a)-weight
   if balance(angles[0])*balance(angles[-1])>0:continue
   a=brentq(balance,angles[0],angles[-1])
   balanced.append(dict(shape=shape,grid=grid,ref_shift_mm=dz*1000,alpha=a,extra_tail_lift_N=tail(a),drag_before_elevator_N=field(a,'drag')))
save('balance',balanced)
