import sys,itertools,csv,json
sys.path.insert(0,'../A04')
from mass import devices
import numpy as np
boxes=[(n,np.array(p)-np.array(s)/2,np.array(p)+np.array(s)/2) for n,m,p,s,c in devices[:7]]
for n,c,g,v,f in json.load(open('../A04/Belly/mesh.json')):
 if 'Lid' in n:boxes.append((n,np.min(v,axis=0),np.max(v,axis=0)))
def fits(lo,hi,h):
 for x,y,z in itertools.product(*zip(lo-h,hi+h)):
  f=1-(max(-330-x,0)/137)**2-(max(x-298,0)/167)**2
  if f<=0 or (y/103)**4+((z+110)/81)**4>f*f:return False
 return True
with open('fit.csv','w') as f:
 w=csv.writer(f);w.writerow(['A04_box','inside_ideal_loft','uniform_box_expansion_mm'])
 for n,l,u in boxes:
  a,b=0,100
  for _ in range(30):
   h=(a+b)/2
   if fits(l,u,h):a=h
   else:b=h
  w.writerow([n,fits(l,u,0),round(a,2)])
