import cadquery as cq
p=cq.importers.importStep('A07-M54.step')
ss=p.solids().vals()
print('solids',len(ss),'valid',[s.isValid() for s in ss])
assert len(ss)==3 and all(s.isValid() for s in ss)
for s in ss:
 b=s.BoundingBox()
 print('bbox mm',b.xmin,b.ymin,b.zmin,b.xmax,b.ymax,b.zmax)
assert abs(max(s.BoundingBox().ylen for s in ss)-1800)<.001
