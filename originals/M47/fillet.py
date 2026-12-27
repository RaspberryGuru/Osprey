import numpy as np
from scipy.ndimage import distance_transform_edt as edt,gaussian_filter,label
def fillet(vol,O,step,radius=50):
    # Only the solid pod and two inboard wing halves, before adding other hardware.
    # A spherical closing of their union approximates the rolling-ball envelope.
    # Extend with empty space at top/bottom, keep enough wing beyond the junction.
    region=np.s_[45:260,:177,:692]
    src=vol[region].astype(bool)
    # Mirror across the centreline to keep the sacrificial STL cap out of the rolling path.
    src=np.concatenate((src[:,50:25:-1],src[:,25:]),1)
    d=edt(~src)
    centers=d>radius/step
    swept=edt(~centers)
    changed=(swept>radius/step)&~src
    # Reject isolated raster dents away from concave junctions.
    tags,N=label(changed)
    sizes=np.bincount(tags.ravel());sizes[0]=0
    zz,yy,xx=np.indices((1,1,1))
    x=O[0]+step*np.arange(src.shape[2])
    y=O[1]+step*np.arange(src.shape[1])
    z=O[2]+step*(np.arange(src.shape[0])+45)
    print("Raw groups",N,sorted(sizes,reverse=True)[:12],flush=True)
    added=(sizes[tags]>=250)&(y[None,:,None]>22)&(y[None,:,None]<190)&(x[None,None,:]>-330)&(x[None,None,:]<435)
    iz,iy,ix=np.nonzero(added)
    for v in [x[ix],y[iy],z[iz],d[added]*step]:
        print(v.min(),v.max(),flush=True)
    print("added half volume cm3",added.sum()*step**3/1000,flush=True)
    np.savez_compressed("blend.npz",x=x,y=y,z=z,added=added,src=src)
    vol[region]|=added
