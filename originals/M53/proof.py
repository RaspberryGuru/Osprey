from pathlib import Path
import numpy as np, csv
a=np.loadtxt('momentum.csv',delimiter=',',skiprows=1)
np.testing.assert_allclose(a[:4,1:4],np.loadtxt('air2_start.csv',delimiter=','),rtol=1e-9)
assert abs(a[:,1:4]-a[:,4:7]).max()<1e-8
print('A07 startup and mass-weighted force residuals',np.abs(a[:,1:4]-a[:,4:7]).max(0))
for dx,blocked,holes in [(6,1947,108),(3,8099,113)]:
    x,y,z,count,dirid=np.load(f'leaks{dx}.npy').T
    assert not np.any(count%2)
    assert ((dirid==5)&(x<300)&(y>510)).sum()==holes
    print(dx,'mm: fraction of open vertical paths in outer wing sample',holes/(holes+blocked))
for f in Path('raw').glob('*.npz'):
    with np.load(f) as q:
        assert np.isfinite(q['ux']).all()
        assert abs(q['cv']-q['avg']).max()<1e-8
        t,d,l,m=np.load(f.with_suffix('.npy')).T
        r=t>round(t[-1])/2
        np.testing.assert_allclose(q['avg'],[d[r].mean(),l[r].mean()],atol=1e-9)
        print(f.stem,'flux residual',np.max(abs(q['cv']-q['avg'])))
for f in Path('raw').glob('*.npy'):
    a=np.load(f)
    assert np.isfinite(a).all() and (np.diff(a[:,0])>0).all()
for name in ['C0','Wall0','Wall1','Wall2','Wall3','Order']:
    p=Path(name)
    a=np.loadtxt(p/'postProcessing/loads/0/coefficient.dat')
    assert len(a)==600 and np.isfinite(a).all()
    if name!='Order':assert 'Mesh OK' in (p/'check').read_text()
    print(name,'last 50-iteration CL and CD',a[-50:,[3,1]].mean(0))
    assert abs(a[-50:,3].mean()-a[-100:-50,3].mean())<.005
    assert abs(a[-50:,1].mean()-a[-100:-50,1].mean())<.001
assert abs(np.loadtxt('uniform.csv',delimiter=',',skiprows=1)[:,2]-1).max()<1e-10
print('Numerical reproduction checks passed. No flight validation implied.')
from cuts import native
for y in (320,545,600,740):
    a=native(y)[:,0]
    i=np.argmin(a[:,0]);z=a[np.arange(i-8,i+9)]
    coeff=np.linalg.lstsq(np.column_stack((2*z,np.ones(len(z)))),(z*z).sum(1),rcond=None)[0]
    print('LE circle fit, y and R in mm',y,np.sqrt((coeff[:2]**2).sum()+coeff[2]))
for d in [6,3,1.5]:
    t,drag,lift,m=np.load(f'raw/{d}_native_0_1_8_600.npy').T
    print('Matched design, dx, CL, CD',d,lift[t>5].mean(),drag[t>5].mean())
