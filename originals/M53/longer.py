from vrun import *
for kind,shift,box in [('base',.5,1.),('seal',0.,1.),('basenodamp',0.,1.),('base',0.,1.5),('native',0.,1.)]:
    k,h=run(6,kind,shift,30,box)
    np.save('raw/'+k+'_30T',h)
