from config import *
import json,csv,math
from pathlib import Path
from mass import devices
routes=[]
def run(name,kind,d,*p,group='pod'):
 length=sum(math.dist(a,b) for a,b in zip(p,p[1:]))
 routes.append(dict(name=name,kind=kind,d=d,group=group,mm=round(length),allowance_mm=round(length*1.15),points=p))
run('6S to distribution','Power',8,(-2,27,-105),(9,28,-105),(12,39,-96))
run('6S to converter','Power',6,(-190,30,-120),(-198,67,-120),(-240,67,-120),(-240,31,-115))
run('Main feed to saddle','Power',8,(29,61,-93),(45,70,-93),(93,70,-93),(102,73,-70),(102,73,-42))
run('DC supply to changeover','Supply',4,(-255,31,-110),(-255,76,-91),(-18,76,-91),(8,76,-122),(8,12,-122),(10,12,-109))
run('Backup to changeover','Supply',4,(-58,0,-57),(1,0,-57),(5,0,-91),(12,0,-102))
run('Protected supply to FC','Supply',4,(28,0,-107),(38,0,-70),(49,0,-63))
run('Actuator supply to saddle','Supply',4,(17,12,-109),(32,36,-90),(32,55,-65),(95,67,-52),(95,67,-42))
for n,x,y,z in [('Pi 5',245,31,-64),('KU5P',170,58,-130)]:
 run('Converter to '+n,'Supply',4,(-280 if x==245 else -268,31,-115),(-280 if x==245 else -268,82 if x==245 else 80,-73 if x==245 else -130),(115,82 if x==245 else 80,-73 if x==245 else -130),(x,77,z),(x,y,z))
run('Tilt servo supply','Supply',3,(24,12,-110),(34,29,-142),(42,47,-164),(X,45,-165),(X,45,Z+18))
run('Tilt command and feedback','Signal',3,(74,20,-63),(75,33,-95),(75,33,-155),(45,57,-153),(-385 if not belly else 73,57,-153),(X,33,-155),(X,39,Z+12))
run('Camera to Pi CSI','Camera',5,(X,-30,Z),(X,-30,-148),((74 if belly else -360),-81,-138),(115,-81,-138),(148,-81,-63),(196,-81,-63),(196,-31,-63))
run('ELRS to FC','Signal',3,(-90,-66,-91),(-75,-68,-68),(35,-68,-68),(65,-20,-63))
run('ELRS antenna lead','Signal',2,(-130,-66,-91),(-165,-77,-91),(-180,-99,-82))
run('Pitot pressure pair','Sensor',5,(-419,43,-74),(-370,51,-90),(-356,51,-90))
run('Airspeed to FC','Sensor',3,(-323,51,-90),(-305,-65,-63),(-200,-65,-63),(-168,-57,-55),(30,-57,-55),(80,-20,-60))
run('Navigation and control to saddle','Signal',5,(92,-20,-63),(102,-43,-61),(102,-73,-42))
def ext(n,k,d,*p,g='air'):run(n,k,d,*p,group=g)
for side,i in [('Port',-1),('Starboard',1)]:
 y=i*475
 ext(side+' drive DC','Power',6,(102,73,-20),(90,73,-12),(90,y,-12),(-30,y,14))
 ext(side+' drive phases','Power',6,(-30,y,14),(-120,y,29),(-195,y,30))
 ext(side+' tilt and ESC','Signal',4,(102,-73,-20),(130,-73,1),(130,y,1),(-115,y,24))
 ext(side+' aileron','Signal',3,(130,y,1),(147,i*625,1))
 for tail in ['V','H']:
  ext(side+(' ruddervator' if tail=='V' else ' rudder'),'Signal',4,(130,i*315,1),(130,i*302,-14),(790,i*302,-14),(790,i*236,47) if tail=='V' else (790,i*315,42),g=tail)
ext('H elevator','Signal',3,(790,302,-14),(795,233,-18),g='H')
ext('Rear drive DC','Power',6,(90,315,-12),(116,329,-18),(530,329,-18),(530,25,-19))
ext('Rear ESC signal','Signal',3,(130,302,-14),(530,302,-14),(530,25,-12))
ext('Rear drive phases','Power',6,(530,25,-19),(530,0,15))
for t in ['V','H']:
 ext(t+' GNSS and compass','Sensor',4,(102,-73,-20),(153,-73,-10),(153,-332,-13),(795,-332,-13),(800,0,260) if t=='V' else (800,-315,152),g=t)
with open('routes.csv','w') as f:
 w=csv.DictWriter(f,fieldnames=routes[0]);w.writeheader();w.writerows(routes)
for g in ['pod','air','V','H']:print(g,sum(r['mm'] for r in routes if r['group']==g))
# Envelope screen ignores the two terminal contact points
for r in routes:
 if r['group']!='pod':continue
 for n,_,c,dim,_ in devices[:-1]:
  if any(all(abs(u-v)<w/2-.01 for u,v,w in zip(p,c,dim)) for p in [tuple(x+(y-x)*i/200 for x,y in zip(a,b)) for a,b in zip(r['points'],r['points'][1:]) for i in range(1,200)]):
   print('crossing',n,r['name'])
# Local crowding of the illustrative pod bundles, including jacket diameters
import numpy as np
from scipy.spatial import cKDTree
runs=[r for r in routes if r['group']=='pod']
def sample(r):
 return np.vstack([np.linspace(a,b,math.ceil(math.dist(a,b))+1) for a,b in zip(r['points'],r['points'][1:])])
with open('crowding.csv','w') as f:
 w=csv.writer(f);w.writerow(['first','second','gap_mm','first_x','first_y','first_z'])
 for i,r in enumerate(runs):
  cloud=sample(r)
  for s in runs[:i]:
   D,_=cKDTree(sample(s)).query(cloud)
   gap=D.min()-(r['d']+s['d'])/2
   if gap<3:w.writerow([r['name'],s['name'],round(gap,1),*cloud[D.argmin()].round(1)])
