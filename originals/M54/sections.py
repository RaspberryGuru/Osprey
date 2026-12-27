import numpy as np,sys,csv
from scipy.spatial import cKDTree
from pathlib import Path
stations=[121.1,400.1,600.1,738.1,865.1]
def surface():
 f=np.load('native.npz')
 v=f['xyz'][f['faces']]*1000
 a=v.reshape(-1,3);b=np.roll(v,-1,axis=1).reshape(-1,3)
 i=(a[:,1]>=0)&(a[:,1]<b[:,1])
 edge_length=np.linalg.norm(a[i]-b[i],axis=1)
 print('Surface, edges mm',np.percentile(edge_length,[0,1,10,50,90,99,100]),'below .15',np.sum(edge_length<.15))
 return a,b
def slice_edges(a,b,y):
 i=(a[:,1]<=y)!=(b[:,1]<=y)
 v=a[i];d=b[i]-v
 return (v+d*((y-v[:,1])/d[:,1])[:,None])[:,[0,2]]
def segments(a,b,y,first):
 counts=np.add.reduceat(((a[:,1]<=y)!=(b[:,1]<=y)).astype(int),first)
 assert (counts%2==0).all()
 return slice_edges(a,b,y).reshape(-1,2,2)
def sample(seg):
 n=np.ceil(np.linalg.norm(seg[:,1]-seg[:,0],axis=1)/.025).astype(int).clip(min=1)
 return np.concatenate([np.linspace(*s,m,endpoint=False) for s,m in zip(seg,n)])
def compare(names):
 a,b=surface()
 cad={y:segments(a,b,y,np.arange(0,len(a),3)) for y in stations}
 traces={'CAD':cad}
 table=[]
 for name in names:
    f=np.load(Path(name)/'wall.npz')
    a=f['a']*1000;b=f['b']*1000
    traces[name]={}
    for y in stations:
        seg=segments(a,b,y,f['first'])
        x=sample(cad[y]);z=sample(seg)
        dz=cKDTree(x).query(z)[0];dx=cKDTree(z).query(x)[0]
        traces[name][y]=seg
        table.append([name,y,len(seg),np.percentile(dx,95),np.max(dx),np.percentile(dz,95),np.max(dz),np.ptp(x[:,0]),np.ptp(z[:,0]),np.min(z[:,0])-np.min(x[:,0]),np.max(z[:,0])-np.max(x[:,0])])
 with open('profiles.csv','w') as f:
    w=csv.writer(f);w.writerow('case y_mm segments cad_wall_p95_mm cad_wall_max_mm wall_cad_p95_mm wall_cad_max_mm CAD_chord_mm wall_chord_mm LE_shift_mm TE_shift_mm'.split());w.writerows(table)
 return traces
if __name__=='__main__':compare(sys.argv[1:])
