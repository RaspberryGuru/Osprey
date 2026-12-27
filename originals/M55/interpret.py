from pathlib import Path
import numpy as np,csv
def parts(path):
 w=np.load(path/'wall.npz');x,y,z=w['centre'].T*1000
 up=w['area'][:,2]<0;f=w['F'][:,1]
 masks=[('Whole aircraft',x<1000),('Nose, forward of −400',x< -400),('Nose, forward of −480',x< -480),
 ('Central band, root zone included',(y<95)&(x<480)),('Pod afterbody, 390 to 480',(x>390)&(x<480)&(y<95)),('Pod end, 450 to 480',(x>450)&(x<480)&(y<95)),('Wing, outside 520',y>520),('Tips, outside 774',y>=774),
 ('Aft hardware, 480 to 730',(x>=480)&(x<730)),('Whole tail, aft of 730',x>=730),
 ('Inner tail, within 290',(x>=730)&(y<290)),('Inner tail, aft of 824',(x>=824)&(y<290)),('Inner tail, aft of 840',(x>=840)&(y<290))]
 for title,mask in masks:
    yield [str(path),title,f[mask&up].sum(),f[mask&~up].sum(),f[mask].sum()]
if __name__=='__main__':
 with open('pressure-patches.csv','w') as t:
    out=csv.writer(t);out.writerow(['case','region_mm','up_facing_N','remaining_N','both_N'])
    for p in ['../M54/adapt6','../M54/native10','native6','native8','limited6','limited8','native10','limited10','native12','limited12']:
        if (Path(p)/'wall.npz').exists():out.writerows(parts(Path(p)))
