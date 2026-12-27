from pathlib import Path
import shutil,sys,re,numpy as np
def prepare(name,alpha,change=None,cache='cache',cycles=80):
 d=Path(name)
 d.mkdir()
 for p in ('system','constant','0'):
  shutil.copytree(cache+'/'+p,d/p)
 a=np.deg2rad(alpha)
 u=np.array([np.cos(a),0,np.sin(a)])
 def v(q):return '('+' '.join(str(float(i)) for i in q)+')'
 for file in ('0/U','system/controlDict'):
  f=d/file
  s=f.read_text()
  if file=='0/U':s=re.sub(r'uniform \([^)]*\)','uniform '+v(14*u),s)
  else:
   s=re.sub(r'dragDir .*?; liftDir .*?;',f'dragDir {v(u)}; liftDir {v([-u[2],0,u[0]])};',s)
   s=s.replace('endTime 160;', f'endTime {cycles};').replace('writeInterval 80;',f'writeInterval {cycles};')
  f.write_text(s)
 if change is not None:
  from shapes import morph
  morph(d,change)
if __name__=='__main__': prepare(sys.argv[1],float(sys.argv[2]))
