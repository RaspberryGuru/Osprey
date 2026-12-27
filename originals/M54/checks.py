import numpy as np, csv, re,json
from pathlib import Path
from evaluate import qS, tail, check,loads
def quality(case):
 root=Path(case)
 gm=(root/'geometry.log').read_text()
 mesh=(root/'mesh.log').read_text()
 def read(regex):
    hits=re.findall(regex,gm)
    return int(hits[-1]) if hits else 0
 layer=tail(r'\nbody +\d+ +([\d.]+)',mesh)
 weak=read(r'small determinant.*?number of cells: (\d+)')
 concave=read(r'Concave cells .*?number of cells: (\d+)')
 wgt=read(r'small interpolation weight .*?number of faces: (\d+)')
 mn=tail('Face interpolation weight : minimum: (\\S+)',gm)
 issues=read(r'Failed (\d+) mesh checks')
 log=(root/'forces.log').read_text()
 return [case,layer,weak,concave,wgt,mn,issues,log.count('bounding k,'),log.count('bounding omega,')]
def probes(case):
 w=np.load(case+'/wall.npz')
 x,y,z=w['centre'].T*1000
 sizes=np.linalg.norm(w['area'],axis=1)**.5*1000
 for label,xc,zc in [('LE',11.65,-1.24),('TE',225,3.72)]:
    sel=(abs(y-600)<3)&(abs(x-xc)<.7325)&(abs(z-zc)<.611)
    closest=np.min(np.linalg.norm(w['centre']*1000-[xc,600,zc],axis=1))
    yield [case,label,int(sel.sum()),closest,*([np.min(sizes[sel]),np.median(sizes[sel]),np.max(sizes[sel])] if sel.any() else ['','',''])]
def transient():
 p=Path('pilot6')
 a=np.loadtxt(p/'postProcessing/loads/0/coefficient.dat')[:,[0,1,3,5]]
 assert len(a)==500 and np.allclose(a[:,0],np.arange(1,501)/500.)
 a[:,1:3]*=qS
 log=(p/'forces.log').read_text()
 co=np.array(re.findall('Courant Number mean: (\\S+) max: (\\S+)',log),float)
 w=np.load(p/'wall.npz')
 pres=qS*np.array([tail(r'\bC'+i+r' +: [^\n]+?pressure: (\S+)',log) for i in 'dl'])
 return dict(odd=a[300::2,1:].mean(0).tolist(),even=a[301::2,1:].mean(0).tolist(),avg=a[-200:,1:].mean(0).tolist(),split=(a[-100:,1:].mean(0)-a[-200:-100,1:].mean(0)).tolist(),CoMean=co[:,0].mean(),CoPeak=co[:,1].max(),error_N=max(abs(pres-w['F'].sum(0))),local=tail('sum local = ([^,]+)',log))
if __name__=='__main__':
 import sys
 cases=sys.argv[1:]
 with open('quality.csv','w') as f:
    w=csv.writer(f);w.writerow('case avg_layers low_determinant_cells concave_cells low_weight_faces minimum_weight failed_geometry_checks bounded_k_events bounded_omega_events'.split())
    for case in cases:w.writerow(quality(case))
 with open('probes.csv','w') as f:
    w=csv.writer(f);w.writerow('case probe count closest_mm min_mm median_mm max_mm'.split())
    for case in cases:w.writerows(probes(case))
 if Path('pilot6/wall.npz').exists():Path('pilot.json').write_text(json.dumps(transient(),indent=2))
