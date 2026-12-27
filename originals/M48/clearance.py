import numpy as np,json
from pathlib import Path
from shapes import transform
import csv
# Evaluate ideal analytic A07 section law, outside the blend and through the straight spar endpoints.
def cases_from_file():return {'B':{'p':[0]*4},**json.loads(Path('selection.json').read_text())}
def profile(y):
 b=abs(y);l=max(0,(b-774)/126);chord=260-70*b/900
 start=65-chord/4+118*l**3;end=65+chord*.75-28*l**4
 x=(1-np.cos(np.linspace(0,np.pi,1801)))/2
 p=np.where(x<.4,.4,.6);m=.02*(1-((x-.4)/p)**2);theta=np.arctan(.04*(.4-x)/p**2)
 h=.6*(.2969*np.sqrt(x)-.126*x-.3516*x*x+.2843*x**3-.1036*x**4)
 h=np.concatenate((h,-h[::-1]));x=np.r_[x,x[::-1]];theta=np.r_[theta,theta[::-1]];m=np.r_[m,m[::-1]]
 X=start+(end-start)*(x-h*np.sin(theta))
 z=chord*(m+h*np.cos(theta))*(1-.68*l**4)+40*l**2.35+(X-65)*np.tan(np.deg2rad(2*b/900))
 return np.column_stack([X,np.full_like(X,y),z])/1000
def screen():
 cases=cases_from_file();rows=[]
 for y in np.r_[503:776,775.5]:
  base=profile(y)
  for key,c in cases.items():
   x,_,z=transform(base,c['p']).T*1000
   gap=[np.min(np.hypot(x-xx,z-4))-r for xx,r in [(74,7.3),(156,4.3)]]
   rows.append([key,y,*gap])
 with open('clearance.csv','w',newline='') as f:
  w=csv.writer(f);w.writerow(['case','y_mm','main_bore_skin_mm','secondary_bore_skin_mm']);w.writerows(rows)
 for key in cases:
  a=np.array([r[1:] for r in rows if r[0]==key]);print(key,a[:,1:].min(0),a[a[:,1:].argmin(0),0])
if __name__=='__main__':screen()

def minimum(P):
 from scipy.spatial import cKDTree
 from shapes import shifts
 gaps=np.full((len(P),2),np.inf)
 for y in np.r_[503:775:8,775,775.5]:
  sec=profile(y)*1000
  tree=cKDTree(sec[:,[0,2]])
  dc,tw=shifts(y/1000,P)
  off=.04*np.clip((y-774)/126,0,1)**2.35*1000
  axis=65+1j*off
  z=axis+(np.array([74,156])+4j-axis)/((1+dc)*np.exp(1j*np.deg2rad(tw)))
  dist=tree.query(np.stack([z.real,z.imag],axis=-1))[0]*(1+dc)-[7.3,4.3]
  gaps=np.minimum(gaps,dist)
 return gaps
