from pathlib import Path
import numpy as np,re,csv
def last(s,r):
 x=re.findall(r,s);return float(x[-1]) if x else ''
def results():
 rows=[]
 for n in 'S42 S43 W12 W16 W20 LW12 LW16 LW20 Base12 Round12 Root12 Tip12'.split():
  d=Path(n)
  files=list(d.glob('postProcessing/loads/*/coefficient.dat'))
  if not files:continue
  a=np.loadtxt(files[0],ndmin=2)
  if len(a)<40:continue
  c=a[-20:,[1,3,5]];cd,cl,cm=c.mean(axis=0)
  dd,dl,dm=abs(c.mean(axis=0)-a[-40:-20,[1,3,5]].mean(axis=0))
  chk=(d/'check.log').read_text();log=(d/'forces.log').read_text()
  yl=(d/'y.log').read_text() if (d/'y.log').exists() else ''
  mesh=Path(n[1:] if n.startswith('L') else n)/'mesh.log'
  cont=last(log,r'sum local = ([^,]+)')
  passed=dd/abs(cd)<.01 and dl/abs(cl)<.01 and dm<.002 and cont<.0001
  row=dict(case=n,cells=last(chk,r'cells:\s+(\d+)'),mesh_OK='Mesh OK' in chk,iteration=int(a[-1,0]),alpha_deg=4 if n.startswith('S') else 6,CD=cd,CL=cl,LD=cl/cd,Cm=cm,D_N='' if n.startswith('S') else 47.78676*cd,L_N='' if n.startswith('S') else 47.78676*cl,drag_change_pct=100*dd/abs(cd),lift_change_pct=100*dl/abs(cl),pitch_change=dm,local_error=cont,pass_windows=passed,std_CD=c[:,0].std(),std_CL=c[:,1].std(),p_residual=last(log,r'Solving for p, Initial residual = ([^,]+)'),mean_yplus=last(yl,r'average = (\S+)'),avg_layers=last(mesh.read_text(),r'body +\d+ +(\S+) +0\.') if mesh.exists() else '')
  print(n,len(a),*[round(x,5) for x in [cd,cl,cm]],passed,row['mean_yplus'],row['avg_layers'])
  rows.append(row)
 return rows
if __name__=='__main__':
 rows=results()
 with open('results.csv','w') as f:
  w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
