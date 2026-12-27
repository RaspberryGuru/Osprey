from pathlib import Path
import numpy as np,re,csv
names=['Round','Pod','Wing','Both']
target=37.33
def save(file,rows):
 with open(file+'.csv','w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=rows[0])
  w.writeheader(); w.writerows(rows)
def read(name,angle,grid=10):
 d=Path(name+('Hi' if angle==11 else '')+str(grid))
 a=np.loadtxt(d/'postProcessing/loads/0/coefficient.dat')
 assert a[-1,0]==200
 val=a[:,[1,3,5]]*[47.78676,47.78676,1]
 D,L,M=val[-20:].mean(0)
 dd,dl,dm=abs(val[-40:-20].mean(0)-[D,L,M])
 log=(d/'forces.log').read_text()
 cont=float(re.findall('sum local = ([^,]+)',log)[-1])
 check=(d/'check.log').read_text()
 assert 'Mesh OK' in check and 'End' in log
 return dict(name=name,angle=angle,cells=int(re.search(r'cells:\s+(\d+)',check)[1]),D_N=D,L_N=L,Cm=M,
             drift_D_pct=100*dd/D,drift_L_pct=100*dl/L,delta_Cm=dm,local=cont,
             stable=dd/D<.01 and dl/L<.01 and dm<.002 and cont<1e-4,
             D_previous=D+(val[-40:-20,0].mean()-D),L_previous=val[-40:-20,1].mean())
def match(a,b):
 def point(l,d):
  t=(target-a[l])/(b[l]-a[l])
  if not 0<=t<=1:return np.nan,np.nan,np.nan
  return 7+4*t,a[d]+t*(b[d]-a[d]),a['Cm']+t*(b['Cm']-a['Cm'])
 alpha,D,M=point('L_N','D_N')
 _,prev,_=point('L_previous','D_previous')
 return dict(name=a['name'],alpha_deg=alpha,drag_N=D,Cm=M,previous_drag_N=prev,
   slope_N_deg=(b['L_N']-a['L_N'])/4,bracketed=np.isfinite(D),stable_pair=a['stable'] and b['stable'])
if __name__=='__main__':
 rows=[read(n,a) for n in names for a in [7,11]]
 save('forces',rows)
 matched=[match(*rows[i:i+2]) for i in range(0,len(rows),2)]
 save('matched',matched)
