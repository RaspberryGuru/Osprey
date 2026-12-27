"""One solution-driven remesh. Preserve the geometry boxes and refine the largest measured Cp jumps."""
import numpy as np,json
from pathlib import Path
w=np.load('native6/wall.npz')
cp=w['p']/98
a,b,first=w['a'],w['b'],w['first']
centres=w['centre']
owner=np.repeat(np.arange(len(first)),np.diff(np.r_[first,len(a)]))
# Identify coincident shared edges, including those of polygons with split edges.
_,ids=np.unique(np.round(np.vstack([a,b]),10),axis=0,return_inverse=True)
edges=np.sort(ids.reshape(2,-1).T,axis=1)
order=np.lexsort(edges.T)
ii=np.flatnonzero((np.diff(edges[order],axis=0)==0).all(1))
l,r=owner[order[ii]],owner[order[ii+1]]
jump=abs(cp[l]-cp[r])
pos=(a[order[ii]]+b[order[ii]])/2
assert len(l)>len(first)
zones=[];marks=[]
for key,mask,count in [
 ('shoulder',(pos[:,1]<.29)&(pos[:,0]<.42)&(pos[:,2]>-.095),10),
 ('wing',(pos[:,1]>=.29)&(pos[:,1]<.77)&(pos[:,0]>-.01)&(pos[:,0]<.285),14),
 ('tip',pos[:,1]>=.77,6),
 ('tail',pos[:,0]>.728,8),
 ('support',((pos[:,0]>=.42)&(pos[:,0]<=.728))|((pos[:,1]>.35)&(pos[:,0]<-.01))|(pos[:,2]<-.095),8)]:
 hits=[]
 for j in np.argsort(-jump*mask):
    if not mask[j] or jump[j]<.05:break
    pt=pos[j]
    if hits and np.min(np.linalg.norm(hits-pt,axis=1))<.034:continue
    hits.append(pt)
    x,y,z=pt
    level=8 if key in ('tip','tail') or (key=='wing' and (x<.034 or x>.2)) else 7
    radius=np.array([.012,.023,.012])*(1 if level==8 else 1.6)
    zones.append([key+'Hot'+str(len(hits)),(pt-radius).tolist(),(pt+radius).tolist(),level])
    marks.append([zones[-1][0],*pt,jump[j],level])
    if len(hits)>=count:break
print('Selected',len(zones),'boxes from',len(l),'shared edges',flush=True)
np.savetxt('marks.csv',np.array(marks,dtype=object),header='key,x_m,y_m,z_m,abs_dCp,level',delimiter=',',fmt='%s',comments='')
# Measure actual near-edge resolution at station 600 mm on the same remesh.
# Nested boxes ensure at least one cell centre in each finer collar.
for key,x,z in [('LE',.01165,-.00124),('TE',.225,.00372)]:
 for level in range(8,13):
    h=.5/2**level
    radius=np.array([6*h, .003+5*h, 5*h])
    mid=np.array([x,.6,z])
    zones.append(['probe'+key+str(level),(mid-radius).tolist(),(mid+radius).tolist(),level])
Path('zones.json').write_text(json.dumps(zones,indent=2))
