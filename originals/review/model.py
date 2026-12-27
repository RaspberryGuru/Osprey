import cadquery as cq, numpy as np,json,csv
from mass import *
from math import *
from pathlib import Path
A=cq.Assembly(name='Osprey')
meshes=[];parts={}
white='e0e9ed';dark='23374a';blue='118485';hot='ff733b';black='101f2a'
def add(n,s,c=white,group='frame'):
 if isinstance(s,cq.Workplane):s=s.val()
 assert s.isValid() and s.Volume()>0,n
 parts[n]=s
 A.add(s,name=n,color=cq.Color(*[i/255 for i in bytes.fromhex(c)]))
 v,f=s.tessellate(.45,.22)
 meshes.append([n,c,group,[[round(a,3) for a in p.toTuple()] for p in v],f])
def box(n,pos,size,c=dark,g='frame',r=0):
 s=cq.Workplane().box(*size)
 if r:s=s.edges().fillet(r)
 add(n,s.translate(pos),c,g)
def rod(n,a,b,r,c=dark,g='frame'):
 d=cq.Vector(*b)-cq.Vector(*a)
 add(n,cq.Solid.makeCylinder(r,d.Length,cq.Vector(*a),d.normalized()),c,g)
def section(y,c):
 wires=[]
 for side in [1,-1]:
  pts=[]
  for u in np.linspace(0,pi,36):
   x=(1-cos(u))/2;p=.4 if x<.4 else .6
   m=.02*(1-((x-.4)/p)**2);theta=atan(.04*(.4-x)/p**2)
   t=side*.6*(.2969*sqrt(x)-.126*x-.3516*x*x+.2843*x**3-.1036*x**4)
   pts.append(cq.Vector(65+c*(x-.25-t*sin(theta)),y,c*(m+t*cos(theta))))
  wires.append(cq.Edge.makeSpline(pts))
 return cq.Wire.assembleEdges(wires)
def pod(x,w,h,z):
 face=cq.Workplane('YZ',origin=(x,0,z)).rect(w,h).val()
 return face.fillet2D(min(w,h)*.28,face.Vertices())
add('pod',cq.Solid.makeLoft([pod(*p) for p in [(-365,12,12,-100),(-335,108,100,-100),(-275,153,151,-95),(-180,175,157,-94),(120,178,157,-94),(265,166,150,-94),(310,128,120,-88),(375,30,30,-55)]],True),blue,'skin')
for n,pos,size,c in [('pack',(-95,0,-78),(188,80,80),hot),('Pi',(50,0,-53),(88,62,35),blue),('backup',(48,0,-94),(75,38,26),hot),('FC',(42,0,-131),(50,40,20),blue),('KU5P',(190,0,-85),(164,116,48),blue),('camera',(-270,0,-147),(36,34,30),black),('power',(185,0,-128),(96,62,22),dark),('RX',(42,56,-83),(40,17,15),dark),('GNSS',(-124,0,-27),(30,30,10),dark)]:
 box(n,pos,size,c,'payload',2)
rod('lens',(-270,0,-161),(-270,0,-181),10,black)
rod('pitot',(-335,0,-74),(-455,0,-74),2)
box('saddle',(95,0,-13),(144,152,17),dark)
rod('spine',(244,0,-53),(530,0,-53),10)
rod('rear_post',(530,0,-53),(530,0,0),12)
rod('rear_motor',(530,0,0),(530,0,35),18,black)
def prop(n,x,y,z,front):
 rod(n+'hub',(x-8,y,z) if front else (x,y,z-8),(x+8,y,z) if front else (x,y,z+8),12,hot)
 for i in [-1,1]:
  box(n+str(i),(x,y+66*i,z),(5,122,18) if front else (18,122,5),black,'frame',2)
prop('aft',530,0,43,False)
for x,r in [(74,7),(156,4)]:rod('carbon'+str(x),(x,-888,4),(x,888,4),r,black,'spar')
for i in [-1,1]:
 s=str(i);y=475*i;b=315*i
 for j,(l,h,c) in enumerate([(0,795,white),(795,835,hot),(835,900,dark)]):
  add('wing'+s+'_'+str(j),cq.Solid.makeLoft([section(i*v,260-70*v/900) for v in (l,h)],True),c,'skin')
 rod('boom'+s,(72,b,-18),(808,b,-18),8)
 box('socket'+s,(134,b,-14),(135,25,25),dark,'frame',6)
 box('fin'+s,(800,b,57),(110,9,150),white,'frame',4)
 box('rudder'+s,(871,b,63),(31,9,134),blue,'frame',3)
 box('tip'+s,(800,b,138),(110,9,12),hot)
 for xx in [-140,140]:box('foot'+s+str(xx),(xx,51*i,-165),(30,14,27),dark)
 box('skid'+s,(0,51*i,-179),(378,12,16),black,'frame',5)
 box('arm'+s,(-10,y,17),(248,32,32),dark,'frame',10)
 rod('pivot'+s,(-120,y-23,30),(-120,y+23,30),20,hot)
 rod('shaft'+s,(-195,y,30),(-120,y,30),10)
 rod('motor'+s,(-219,y,30),(-180,y,30),19,black)
 prop('prop'+s,-230,y,30,True)
 # indicative aileron hinge trace
 rod('hinge'+s,(178,535*i,12),(162,827*i,11),1.6,blue,'skin')
box('stab',(787,0,-18),(74,630,9),white,'frame',4)
box('elevator',(837,0,-18),(26,605,8),blue,'frame',3)
payload=[n for n,c,g,v,f in meshes if g=='payload']
for j,n in enumerate(payload):
 for m in payload[:j]:assert parts[n].intersect(parts[m]).Volume()<.01,(n,m)
 print(n,round(parts[n].intersect(parts['pod']).Volume()/parts[n].Volume(),4))
A.export('Osprey.step')
assert cq.importers.importStep('Osprey.step').val().isValid()
print(len(parts))
Path('viewer.html').write_text(Path('template').read_text().replace('THREELIB',Path('three.js').read_text()).replace('MODELJSON',json.dumps(meshes)))
