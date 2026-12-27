"""Freeze existing A07 voxel masks once so both timestep tests use identical geometry."""
from pathlib import Path
import numpy as np,os,sys
dest=Path(__file__).resolve().parent
os.chdir(dest.parent/'M49');sys.path.insert(0,str(Path.cwd()))
from mesh import raster
for mm in [8,6]:
 m,x,z=raster([0]*4,mm/1000)
 np.savez_compressed(dest/f'a07_{mm}.npz',solid=np.packbits(m),shape=m.shape,x=x,z=z)
 print(mm,m.shape,m.sum())
