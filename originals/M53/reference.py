from cuts import *
import re
base=Path('BT') if Path('BT').exists() else Path('../M48/BT')
mesh=base/'constant/polyMesh'
def arr(data,dtype,count=1,start=0):
    m=re.search(rb'\n(\d+)\n\(',data[start:]);a=start+m.end();l=int(m[1])*count
    return np.frombuffer(data,dtype,l,offset=a),a+np.dtype(dtype).itemsize*l
xyz=arr((mesh/'points').read_bytes(),'<f8',3)[0].reshape(-1,3)
faces=(mesh/'faces').read_bytes()
off,i=arr(faces,'<i4')
indices,i=arr(faces,'<i4',start=i)
owner=arr((mesh/'owner').read_bytes(),'<i4')[0]
stl=np.fromfile(base/'constant/triSurface/body.stl',dtype=[('n','<f4',3),('v','<f4',(3,3)),('att','<u2')],offset=84)['v']
assert np.array_equal(stl.astype(float)*1000,T)
print('STL matches all',len(stl),'triangles')
# pressure zeroGradient -> use owner pressure. Outward fluid normals point into solid.
k=479008
area=[];centres=[]
for j in range(k,len(owner)):
    pts=xyz[indices[off[j]:off[j+1]]]
    area.append(.5*np.cross(pts,np.roll(pts,-1,axis=0)).sum(0))
    centres.append(pts.mean(0))
area=np.array(area);centres=np.array(centres)
assert np.max(abs(area.sum(0)[[0,2]]))<1e-9
c,s=np.cos(np.deg2rad(8)),np.sin(np.deg2rad(8))
rot=np.array([[c,0,s],[-s,0,c]])
p=arr((base/'1/p').read_bytes(),'<f8')[0][owner[k:]]
F=2*1.204*p[:,None]*(area@rot.T)
raw=np.loadtxt(base/'postProcessing/loads/0/coefficient.dat')
loads=raw[:,[1,3]]*(.5*1.204*14**2*.405)
print('D,L on final frame',loads[-1],'mean, last 0.4s',loads[raw[:,0]>.6].mean(0))
print('pressure alone',F.sum(0),'remainder',loads[-1]-F.sum(0))
x,y,z=centres.T
out=y>.510
print('pressure outboard y>510mm',F[out].sum(0))
print('near 600 mm section')
station=(y>.56)&(y<.64)
print(F[station].sum(0),'approx CL',F[station,1].sum()/(.5*1.204*196*2*.08*.213333))
np.savetxt('pressure.csv',np.column_stack([centres,area,p,F]),delimiter=',',header='x,y,z,Sx,Sy,Sz,p_kinematic,D_mirrored_N,L_mirrored_N',comments='')
