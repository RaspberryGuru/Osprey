from audit import *
def load(name):
 return list(csv.DictReader(open(name+'.csv')))
def field(a,b,k,lift=weight):
 return float(a[k])+(lift-float(a['lift']))/(float(b['lift'])-float(a['lift']))*(float(b[k])-float(a[k]))
def history(d):
 return np.loadtxt(next(Path(d).glob('postProcessing/loads/*/coefficient.dat')))[:,[1,3,5]]*[Q,Q,1]
def fit(r,n):
 D,L,M=history(r['case'])[n-20:n].mean(0)
 return dict(drag=D,lift=L,Cm=M)
rows=load('forces')
assert len(rows)==16
results=[];balances=[];regions=[];windows=[]
pres={r['case']:r for r in load('pressure_regions')}
for grid in ['8','10']:
 for shape in ['A06','H60','A07','R50']:
  a,b=[r for r in rows if r['grid']==grid and r['shape']==shape]
  assert float(a['lift'])<weight<float(b['lift'])
  def interp(key,l=weight):return field(a,b,key,l)
  D=interp('drag')
  alpha=interp('alpha')
  slope=(float(b['drag'])-float(a['drag']))/(float(b['lift'])-float(a['lift']))
  results.append(dict(shape=shape,grid=grid,D_N=D,slope=slope,L_over_D=weight/D,alpha_deg=alpha,Cm=interp('Cm')))
  for n in [100,120,140,160]:
   low,high=fit(a,n),fit(b,n)
   windows.append(dict(shape=shape,grid=grid,last_iteration=n,drag_N=field(low,high,'drag'),Cm=field(low,high,'Cm')))
  aa,bb=[dict(pres[r['case']],lift=r['lift']) for r in (a,b)]
  regions.append(dict(shape=shape,grid=grid,**{k:field(aa,bb,k) for k in pres[a['case']] if k!='case'}))
  for dz in [0,.03,.06]:
   def tail(l):
    rad=np.deg2rad(interp('alpha',l))
    fx=interp('drag',l)*np.cos(rad)-l*np.sin(rad)
    return (interp('Cm',l)*Q*.226815-dz*fx)/(.696*np.cos(rad)+(.034-dz)*np.sin(rad))
   l=brentq(lambda l:l+tail(l)-weight,float(a['lift']),float(b['lift']))
   balances.append(dict(shape=shape,grid=grid,ref_shift_mm=1000*dz,alpha_deg=interp('alpha',l),incremental_tail_lift_N=tail(l),drag_excluding_elevator_N=interp('drag',l)))
save('window_sensitivity',windows);save('balance',balances);save('pressure_matched',regions)
deltas=[]
for g in ['8','10']:
 gdata={r['shape']:r for r in results if r['grid']==g}
 for test,ref in [('A07','A06'),('A07','H60'),('R50','A07'),('R50','A06')]:
  diff=gdata[test]['D_N']-gdata[ref]['D_N']
  deltas.append(dict(grid=g,test=test,reference=ref,delta_drag_N=diff,delta_drag_pct=100*diff/gdata[ref]['D_N'],delta_aero_W=14*diff))
save('differences',deltas)
loc=load('local')
assert len(loc)==2
a,b=loc
d=float(b['drag'])-float(a['drag']);l=float(b['lift'])-float(a['lift'])
sens=[]
for row in results:
 if row['shape'] not in ('A07','R50'):continue
 sens.append(dict(slope_source=row['shape']+' grid '+row['grid'],slope=row['slope'],delta_D_at_8deg_N=d,delta_L_at_8deg_N=l,approx_delta_D_equal_lift_N=d-row['slope']*l))
save('local_sensitivity',sens)
