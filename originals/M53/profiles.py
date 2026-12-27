from cuts import *
def sample_lbm(file):
    g=np.load(Path('raw')/file)
    x,z,so,p,u=[g[k] for k in ['x','z','solid','cp','ux']]
    j=np.where(so.any(axis=0))[0];t=len(z)-so[::-1].argmax(axis=0)[j]; b=so.argmax(axis=0)[j]-1
    seg=section(600)
    xi=(x[j]-seg[:,:,0].min())/np.ptp(seg[:,:,0])
    return xi,p[t,j],p[b,j]
def sample_foam(name):
    x,z,p,h,ds=np.loadtxt(name+'/surface.csv',delimiter=',',skiprows=1).T
    xi=(x-(65-213.333333/4))/213.333333
    j=xi.argmin()
    r=(np.arange(2000)+.5)*.0005
    return r,np.interp(r,xi[j:],p[j:]),np.interp(r,xi[:j][::-1],p[:j][::-1])
if __name__=='__main__':
 for name,(xi,top,bot) in [('6 mm',sample_lbm('6_base_0_1_8_600_30T.npz')),('3 mm',sample_lbm('3_base_0_1_8_600_10T.npz')),('fitted',sample_foam('Wall1'))]:
    print(name)
    x=(np.arange(1000)+.5)/1000
    a=np.interp(x,xi,top);b=np.interp(x,xi,bot)
    for start,end in [(0,.25),(.25,.5),(.5,.75),(.75,1),(0,1)]:
        k=(x>start)&(x<end)
        print(start,end,round(a[k].mean(),3),round(b[k].mean(),3),round((b-a)[k].mean(),3))
