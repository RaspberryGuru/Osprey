from wall import *
import csv
def report(d):
 p=Path(d)
 co=arr((p/'1/Co').read_bytes(),'<f8')[0]
 mesh=p/'constant/polyMesh'
 x=arr((mesh/'points').read_bytes(),'<f8',3)[0].reshape(-1,3)
 faces=(mesh/'faces').read_bytes()
 off,i=arr(faces,'<i4');idx,i=arr(faces,'<i4',start=i)
 o=arr((mesh/'owner').read_bytes(),'<i4')[0];n=arr((mesh/'neighbour').read_bytes(),'<i4')[0]
 k=co.argmax()
 fs=np.r_[np.flatnonzero(o==k),np.flatnonzero(n==k)]
 c=x[np.unique(np.concatenate([idx[off[i]:off[i+1]] for i in fs]))].mean(0)
 return [d,len(co),*np.percentile(co,[50,95,99,100]),np.mean(co>1)*100,np.mean(co>5)*100,*(c*1000)]
if __name__=='__main__':
 with open('courant.csv','w') as f:
    w=csv.writer(f);w.writerow('case n p50 p95 p99 peak pct_above_one pct_above_five peak_x_mm peak_y_mm peak_z_mm'.split())
    for case in sys.argv[1:]:w.writerow(report(case))
