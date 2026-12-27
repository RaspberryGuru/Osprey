"""Geometry observability check. Keep this separate from the aerodynamic merit score."""
import os,sys,numpy as np,csv
from pathlib import Path
from unittest.mock import patch
dest=Path(__file__).resolve().parent
os.chdir(dest.parent/'M49');sys.path.insert(0,str(Path.cwd()))
import mesh
from wing import transform,shifts
pool=mesh.population()
def chord(p,dx,shift):
    def moved(xyz,pp):return transform(xyz,pp)+[0.,0.,dx*shift]
    with patch.object(mesh,'transform',moved):
        m,x0,z0=mesh.raster(p,dx)
    x=x0+(np.arange(m.shape[2])+.5)*dx;y=(np.arange(m.shape[1])+.5)*dx
    valid=(y>.503)&(y<.775)
    line=m[:,valid,:][:,:,(x>-.1)&(x<.34)].any(0).sum(1)*dx*1e3
    return y[valid],line
with (dest/'geometry-screen.csv').open('w') as f:
    w=csv.writer(f)
    w.writerow(['mesh_mm','candidate','row','nominal_chord_change_mm','shift0_mm','shift25_mm','shift50_mm','shift75_mm','spanwise_rms_signal_mm','spanwise_rms_error_mm','phase_sign_flip','flag'])
    for dx in [.008,.006]:
        phases=np.arange(4)*.25
        ref=np.array([chord(pool['A07']['p'],dx,s)[1] for s in phases])
        for k,r in list(pool.items())[1:]:
            vec=[]
            for s in phases:
                y,line=chord(r['p'],dx,s);vec.append(line)
            delta=np.array(vec)-ref
            dc,tw=shifts(y,r['p'])
            # Chord projection on x, including nominal washout, excluding curved tip.
            base=np.arctan(np.tan(np.deg2rad(2*y/.9)))
            intended=(260-70*y/.9)*((1+dc)*(np.cos(np.deg2rad(tw))-np.tan(base)*np.sin(np.deg2rad(tw)))-1)
            rms=lambda x:np.sqrt(np.mean(x*x))
            mu=delta.mean(1)
            err=rms(delta-intended);signal=rms(intended)
            flip=mu.min()<0<mu.max()
            flag='review' if flip or err>=signal else 'resolved chord signal'
            w.writerow([int(1000*dx),k,r['index'],*np.round([intended.mean(),*mu,signal,err],3),bool(flip),flag])
            print(dx,k,round(signal,2),round(err,2),flag,flush=True)
