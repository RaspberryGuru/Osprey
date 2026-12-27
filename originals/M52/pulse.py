from flow import *
def sphere():
 gs=tiny()
 g=gs[-1]
 z,y,x=np.indices(g.shape)
 m=((x-15.5)**2+(z-11.5)**2+(y+.5)**2)<25
 g.solid=idx(m);g.wall=idx(~m & maximum_filter(m,size=3))
 g.q=np.full((len(g.wall),19),.5)
 return gs
if __name__=='__main__':
 ops=Ops();s=Stepper(sphere(),ops,angle=0)
 for j in range(40):
    h=s.advance(16)
    if j%4==0:print(j,h.mean(0),np.std(h,0),flush=True)
