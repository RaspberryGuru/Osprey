"""Replay A07 parametric components with structural cuts suppressed for the exterior."""
from pathlib import Path
import time
start=time.time()
src=Path("model.py").read_text()
exec(src[:src.index('def add(')])
parts={}
def add(n,s,c=white,group='frame'):
 if isinstance(s,cq.Workplane):s=s.val()
 if n.startswith('Port_') or group=='spar' or 'Cruise_Propeller' in n or n.startswith('GNSS'):return
 if group=='bay' and n not in ('Camera_Base','Starboard_Yoke','Starboard_Bearing'):return
 if group not in ('skin','moving','cover','bay'):s=s.translate((0,0,-drop))
 if group=='moving':s=s.rotate((X,0,Z),(X,1,Z),-45)
 assert s.isValid()
 parts[n]=s.translate((0,0,drop))
exec(src[src.index('def box('):src.index('print(\'Fusing roots')].replace('if j==1:w=bores(w)','if j==1:pass'))
exec(src[src.index('seat='):src.index("Path('mesh.json')")])
print('Replay',time.time()-start,list(parts),flush=True)
hull=outer.fuse(*roots).translate((0,0,drop))
assert hull.isValid()
for name,s in parts.items():
 print('fuse',name,round(time.time()-start,1),flush=True)
 hull=hull.fuse(s)
 assert hull.isValid(),name
 print('  ',len(hull.Solids()),hull.Volume(),flush=True)
hull=hull.intersect(block((0,500,0),(2400,1100,1200)))
assert hull.isValid()
for s in hull.Solids():
 b=s.BoundingBox();print('solid',s.Volume(),(b.xmin,b.ymin,b.zmin),(b.xmax,b.ymax,b.zmax))
hull.exportBrep('A07.brep')
print('BRep',time.time()-start,flush=True)
cq.exporters.export(hull,'A07-aero.step')
