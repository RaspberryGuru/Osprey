from pathlib import Path
import numpy as np,re,csv
cases=['AH24','AV24','BH24','resume','NH24','NV24','BV16','BV20','high','eight','FV24','fEight']
rows=[]
for name in cases:
 d=Path(name)
 data=list(d.glob('postProcessing/loads/*/coefficient.dat'))
 if not data:continue
 a=np.loadtxt(data[0],ndmin=2)
 if len(a)<2:continue
 c=a[-20:,[1,3,5]]
 cd,cl,cm=c.mean(axis=0)
 chk=(d/'check.log').read_text()
 L=d/'forces.log'
 log=(L if L.exists() else d/'solve.log').read_text()
 def last(s,r):
  l=re.findall(r,s)
  return float(l[-1]) if l else None
 diff=abs(c.mean(axis=0)-a[-40:-20,[1,3,5]].mean(axis=0)) if len(a)>=40 else [None]*3
 tag=dict(resume='BV24',high='BV24_limited',eight='BV24_8deg',fEight='FV24_8deg').get(name,name)
 ylog=(d/'y.log').read_text() if (d/'y.log').exists() else ''
 m={'A':3.732,'B':3.805,'N':3.791,'F':3.805}[tag[0]]
 q=.5*1.204*14**2*.405
 print(tag,int(a[-1,0]),'Cd %.4f CL %.4f Cm %.4f L %.1f D %.1f'%(cd,cl,cm,q*cl,q*cd))
 rows.append(dict(case=tag,cells=last(chk,r'cells:\s+(\d+)'),mesh_OK='Mesh OK' in chk,last=int(a[-1,0]),alpha=8 if name in ['eight','fEight'] else 6,CD=cd,CL=cl,Cm=cm,drag_N=cd*q,lift_N=cl*q,weight_N=m*9.81,L_D=cl/cd,delta_CD=diff[0],delta_CL=diff[1],delta_Cm=diff[2],std_CD=c[:,0].std(),std_CL=c[:,1].std(),p_initial=last(log,r'Solving for p, Initial residual = ([^,]+)'),Ux_initial=last(log,r'Solving for Ux, Initial residual = ([^,]+)'),continuity=last(log,r'sum local = ([^,]+)'),yplus_mean=last(ylog,r'average = (\S+)'),max_skew=last(chk,r'Max skewness = (\S+)'),max_nonorth=last(chk,r'non-orthogonality Max: (\S+)')))
if rows:
 with open('results.csv','w') as f:
  w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
