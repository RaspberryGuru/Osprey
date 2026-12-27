from pathlib import Path
import sys,numpy as np,gmsh as g
g.initialize();m=g.model;geo=m.geo;g.option.setNumber("General.Terminal",1)
h=float(sys.argv[1]);c=.226815
points=[]
for i in range(160):
 th=np.pi*i/80;x=(1-np.cos(th))/2;p=.4 if x<.4 else .6
 a=np.arctan(.04*(.4-x)/p**2);y=.02*(1-((x-.4)/p)**2)
 t=(1 if i<80 else -1)*.6*(.2969*np.sqrt(x)-.126*x-.3516*x*x+.2843*x**3-.1036*x**4)
 points.append(geo.addPoint(x-t*np.sin(a),y+t*np.cos(a),0,h*(.23+np.sin(th)**2)))
e=[geo.addSpline(points[:81]),geo.addSpline(points[80:]+[points[0]])]
outer=[geo.addPoint(x,y,0,1) for x,y in [(-10,-10),(19,-10),(19,10),(-10,10)]]
lines=[geo.addLine(outer[j-1],outer[j]) for j in range(4)]
geo.addPlaneSurface([geo.addCurveLoop(lines),geo.addCurveLoop(e)]);geo.synchronize()
bl=m.mesh.field.add('BoundaryLayer')
m.mesh.field.setNumbers(bl,'CurvesList',e)
for k,v in dict(Quads=1,Size=h/45,Ratio=1.18,Thickness=.023,SizeFar=h).items():m.mesh.field.setNumber(bl,k,v)
m.mesh.field.setNumbers(bl,'FanPointsList',[points[80]])
m.mesh.field.setNumbers(bl,'FanPointsSizesList',[18])
m.mesh.field.setAsBoundaryLayer(bl)
m.mesh.generate(2)
ids,xyz,_=m.mesh.getNodes();remap={k:i for i,k in enumerate(ids)};xy=xyz.reshape(-1,3)[:,:2]*c;N=len(ids)
polys=[]
for typ,_,a in zip(*m.mesh.getElements(2)):
 for row in a.reshape(-1,3 if typ==2 else 4):
  polys.append([remap[i] for i in row])
used=sorted(set(j for q in polys for j in q));xy=xy[used];N=len(used);rmap={k:i for i,k in enumerate(used)};polys=[[rmap[i] for i in q] for q in polys]
edges={};internal=[];patches=dict(body=[],far=[],outlet=[],sides=[])
for i,q in enumerate(polys):
 # CCW in x,z has outward normal -y on near side
 patches['sides']+=[(i,-1,q),(i,-1,[j+N for j in q[::-1]])]
 for a,b in zip(q,q[1:]+q[:1]):
  if (b,a) in edges:internal.append((edges.pop((b,a)),i,[b,b+N,a+N,a]))
  else:edges[a,b]=i
for (a,b),i in edges.items():
 x,z=xy[[a,b]].mean(0)/c
 key='outlet' if x>18.99 else 'far' if x<-9.99 or abs(z)>9.99 else 'body'
 patches[key].append((i,-1,[a,a+N,b+N,b]))
d=Path('constant/polyMesh');d.mkdir(exist_ok=True)
def write(file,cl,arr):
 (d/file).write_text('FoamFile\n{version 2.0; format ascii; class '+cl+'; object '+file+';}\n'+str(len(arr))+'\n(\n'+'\n'.join(arr)+'\n)\n')
write('points','vectorField',[f'({x} {y} {z})' for y in [0,.01] for x,z in xy])
faces=sorted(internal);bnd=[]
for k,v in patches.items():
 typ=dict(body='wall',sides='empty').get(k,'patch')
 bnd.append(f'{k} {{type {typ}; nFaces {len(v)}; startFace {len(faces)};}}');faces+=v
write('faces','faceList',[str(len(f))+'('+' '.join(map(str,f))+')' for i,j,f in faces])
write('owner','labelList',[str(i) for i,j,f in faces]);write('neighbour','labelList',[str(j) for i,j,f in sorted(internal)])
write('boundary','polyBoundaryMesh',bnd)
g.finalize()
