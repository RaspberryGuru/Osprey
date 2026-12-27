import cadquery as cq
part=cq.Shape.importBrep('A07.brep')
half=part.intersect(cq.Workplane().box(2400,1200,1200).translate((0,600,0)).val())
assert half.isValid()
print('half mm3',half.Volume(1e-7), 'area mm2 including cut',half.Area(),flush=True)
full=half.fuse(half.mirror('XZ'))
assert full.isValid()
print('full mm3',full.Volume(1e-7), 'area mm2',full.Area(),'solids',len(full.Solids()),'span mm',full.BoundingBox().ylen)
assert abs(full.Volume(1e-7)/half.Volume(1e-7)-2)<.0001
cq.exporters.export(full,'A07-M54.step')
