import cadquery as cq,numpy as np,json
from math import *
src=open('../A06/model.py').read()
exec(src[src.index('stations='):src.index('inner=loft')])
v,f=outer.tessellate(.08,.10)
json.dump(['PodSolid','fff','envelope',[p.toTuple() for p in v],f],open('pod.json','w'))
