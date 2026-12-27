from wing import *
def bend(src,dst):
 b=Path(src+'.stl').read_bytes()
 t=np.frombuffer(b[84:],dtype=[('n','<3f'),('p','<f4',(3,3)),('id','<u2')])['p'].copy()
 x,y,z=t.transpose(2,0,1)
 u=np.clip((y-.78)/.12,0,1);z+=.052*u**2
 x+=.024*u**2
 export(dst+'.stl',t)
if __name__=='__main__':bend('Root','Tip')
