"""Smooth compact vertical pulse at the actual 6-to-3 mm refinement ratio, with uniform control."""
from flow import *
from interface import test
from same import single
import inspect
def variant(func,uniform=False):
    source=inspect.getsource(func)
    source=source.replace('Grid(24,(-720,720,0,960,-720,720))','Grid(6,(-180,180,0,240,-180,180))').replace('Grid(12,(-192,192,0,288,-192,192))','Grid(3,(-48,48,0,72,-48,48))').replace('Grid(12,(-384,384,0,576,-384,384))','Grid(3,(-96,96,0,144,-96,96))')
    source=source.replace('Stepper(gs,ops,speed=0.)','Stepper(gs,ops,speed=0.,coarse=44000)').replace('coarse=22000','coarse=88000')
    x,y,z=[31.5,23.5,31.5] if uniform else [15.5,11.5,27.5]
    source=source.replace('u=1.e-5*m.flatten()',f'u=1.e-5*(m*(np.cos((x-{x})*np.pi/(2*h))*np.cos((y-{y})*np.pi/(2*h))*np.cos((z-{z}+h)*np.pi/(2*h)))**2).flatten()')
    ns=globals().copy()
    exec(source,ns)
    return ns[func.__name__]
if __name__=='__main__':
    ops=Ops();rows=[]
    for h in (3,6):
        j=np.array(variant(test)(ops,h))
        k=np.array(variant(single,True)(ops,h))
        print('pulse width',h*2,'peak relative error',abs(j[:,4]-1).max(),'last',j[-1,4],'uniform',abs(k[:,2]-1).max(),flush=True)
        rows.extend(np.column_stack([j,k[:,2]]))
    np.savetxt('smooth_pulse.csv',rows,delimiter=',',header='halfwidth_cells,step,outer_Pz,inner_Pz,total_Pz,mass_change_per_initial_lattice_impulse,uniform_Pz',comments='')
