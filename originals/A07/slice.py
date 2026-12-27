import cadquery as cq,json
shapes=cq.importers.importStep("Osprey-A07.step").val().Solids()
out={}
for sh in shapes:
 b=sh.BoundingBox()
 if b.xmin>74 or b.xmax<74:continue
 if 619<b.ylen<621:g='roof'
 elif 320<b.ylen<335 and b.xlen>900:g='shell'
 elif 1549<b.ylen<1551:g='spar'
 elif abs(b.ylen-40)<.1 and abs(b.xlen-50)<.1:g='bay'
 else:continue
 sec=cq.Workplane('YZ',origin=(74,0,0)).newObject([sh]).section(0)
 out[g]=[[[p.y,p.z] for p in e.positions([i/80 for i in range(81)])] for e in sec.edges().vals()]
 print(g,len(out[g]))
json.dump(out,open('profiles.json','w'))
