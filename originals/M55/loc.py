from wall import *
def locate(d):
 m=Path(d)/'constant/polyMesh'
 p=m/'sets/underdeterminedCells'
 if not p.exists():return []
 a=p.read_text().split('}')[1].split('//)')[-1]
 ids=np.array(list(map(int,re.findall(r'\d+',a)))[1:])
 if not len(ids):return []
 pts=arr((m/'points').read_bytes(),'<f8',3)[0].reshape(-1,3)
 raw=(m/'faces').read_bytes()
 off,i=arr(raw,'<i4')
 idx,i=arr(raw,'<i4',start=i)
 o=arr((m/'owner').read_bytes(),'<i4')[0]
 n=arr((m/'neighbour').read_bytes(),'<i4')[0]
 bad=[]
 for cid in ids:
    faces=np.r_[np.flatnonzero(o==cid),np.flatnonzero(n==cid)]
    pp=pts[np.unique(np.concatenate([idx[off[j]:off[j+1]] for j in faces]))]
    bad.append([d,int(cid),*pp.mean(0).tolist(),len(faces)])
 return bad
if __name__=='__main__':
 for d in sys.argv[1:]:print(locate(d))
