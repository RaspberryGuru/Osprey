"""Elitist, bounded crossover. This generates the proposed second generation only."""
from evolution import *
from summarize import data,cases
def breed():
 t=data('transient.csv');f=data('fine.csv')
 assert all(r['window_pass']=='True' for r in t+f)
 worst={a['name']:max(float(a['delta_adjusted_N']),float(b['delta_adjusted_N'])) for a,b in zip(t,f) if a['name']==b['name']}
 parents=sorted(set(worst)-{'B'}, key=lambda n:(worst[n],n))[:2]+['B']
 seed=SEED+1
 rng=np.random.default_rng(seed)
 pairs=np.array([[0,1],[0,2],[1,2]])
 selected=pairs[rng.choice(3,size=4096,p=[.5,.25,.25])]
 genes=np.array([cases[k]['p'] for k in parents])
 left,right=genes[selected[:,0]],genes[selected[:,1]]
 # Each parameter inherited or mixed, followed by bounded mutation.
 w=rng.choice([0.,.5,1.],size=left.shape)
 X=left*w+right*(1-w)
 width=bounds[:,1]-bounds[:,0]
 X+=rng.normal(0,.11,size=X.shape)*width
 X=np.clip(X,*bounds.T)
 assert len(np.unique(X,axis=0))==len(X)
 short,H,lab=generation(X,'generation2.csv')
 save('pedigree.csv',['index','parent_1','parent_2'],([i,parents[a],parents[b]] for i,(a,b) in enumerate(selected)))
 Path('parents.json').write_text(json.dumps(dict(seed=seed,worst_delta_N=worst,parents=parents,unevaluated_CFD_shortlist=[dict(index=i,p=X[i].tolist(),score=H[i,3]) for i in short]),indent=2))
if __name__=='__main__':breed()
