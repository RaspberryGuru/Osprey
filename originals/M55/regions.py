from pathlib import Path
import numpy as np,sys,csv
from evaluate import loads,qS,tail
def regions(case):
 p=Path(case)
 w=np.load(p/'wall.npz')
 x,y,z=w['centre'].T
 f=w['F']
 # Use nonoverlapping partitions, on the final saved field.
 masks=[('Tail',x>=.73),('Aft hardware',(x>=.48)&(x<.73)),('Centre and roots',(x<.48)&(y<.29)),('Mid-wing and motors',(x<.48)&(y>=.29)&(y<.52)),('Outer wing',(x<.48)&(y>=.52)&(y<.774)),('Curved tips',(x<.48)&(y>=.774))]
 assert np.all(np.sum([m for key,m in masks],axis=0)==1)
 for key,m in masks:
    yield [case,key,*f[m].sum(axis=0)]
 yield [case,'Shear remainder',*(loads(case)[-1,1:3]-f.sum(0))]
if __name__=='__main__':
 with open('regions.csv','w') as out:
    writer=csv.writer(out);writer.writerow(['case','region','D_N','L_N'])
    for case in sys.argv[1:]:writer.writerows(regions(case))
