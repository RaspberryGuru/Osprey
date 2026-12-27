import cadquery as cq, numpy as np,json,csv
from mass import *
from math import *
from pathlib import Path
A=cq.Assembly(name='Osprey_A02')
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
 return face.fillet2D(min(w,h)*.12,face.Vertices())

outer=cq.Solid.makeLoft([pod(*p) for p in [(-440,14,14,-95),(-395,112,108,-96),(-324,196,156,-94),(320,196,156,-94),(383,24,24,-70)]],True)
def block(center,dims):return cq.Workplane().box(*dims).translate(center).val()
# Opening with separate lower cover
cavity=block((0,0,-94),(638,174,120))
split=block((0,0,-234),(644,250,200))
shell=outer.cut(cavity)
add('Fuselage_Upper',shell.cut(split),blue,'shell')
add('Removable_Belly_Cover',shell.intersect(split),blue,'cover')
for n,mass,pos,size,c in devices:
 x,y,z=pos;l,w,h=size
 if n=='Pi_Camera':
  rod('Camera_Lens',(x,0,-139),(x,0,-164),10,black)
 elif n.startswith('M10'):
  box('Port_GNSS_Pedestal',(800,-315,149),(39,38,12),dark,'frame',2)
 else:
  box(n+'_Carrier',(x,y,-38),(l+6,w+6,8),dark,'carrier',2)
  for k in [-1,1]:
   top=z+h/2
   rod(n+('_Forward_Mount' if k<0 else '_Aft_Mount'),(x+k*(l/2-5),y,top),(x+k*(l/2-5),y,-42),3,dark,'carrier')
 box(n,pos,size,c,'payload' if abs(x)<320 else 'frame',2)
box('Converter_Bay_Divider',(-207,0,-83),(3,165,98),dark,'carrier')
rod('Pitot_Tube',(-393,0,-74),(-528,0,-74),2)
box('Wing_Saddle',(112,0,-13),(146,180,18),dark)
rod('Rear_Lift_Crossbeam',(530,-315,-18),(530,315,-18),11)
box('Rear_Motor_Clamp',(530,0,-13),(50,54,26),blue,'frame',4)
rod('Rear_Lift_Motor',(530,0,0),(530,0,35),18,black)
def prop(n,x,y,z,front):
 rod(n+'_Hub',(x-8,y,z) if front else (x,y,z-8),(x+8,y,z) if front else (x,y,z+8),12,hot)
 for i in [-1,1]:
  box(n+('_Blade_A' if i<0 else '_Blade_B'),(x,y+66*i,z),(5,122,18) if front else (18,122,5),black,'frame',2)
prop('Rear_Lift_Propeller',530,0,43,False)
for x,r in [(74,7),(156,4)]:rod('Main_Carbon_Spar' if x==74 else 'Secondary_Carbon_Spar',(x,-888,4),(x,888,4),r,black,'spar')
for i in [-1,1]:
 s='Port_' if i<0 else 'Starboard_';y=475*i;b=315*i
 box(s+'Rear_Beam_Joint',(530,b,-18),(42,35,32),blue,'frame',4)
 for xx in [74,156]:rod(s+('Front' if xx==74 else 'Rear')+'_Saddle_Brace',(xx,85*i,-17),(xx,b,-17),7)
 for j,(l,h,c) in enumerate([(0,795,white),(795,835,hot),(835,900,dark)]):
  add(s+['Wing','Wing_Accent','Wingtip'][j],cq.Solid.makeLoft([section(i*v,260-70*v/900) for v in (l,h)],True),c,'skin')
 rod(s+'Tail_Boom',(72,b,-18),(808,b,-18),8)
 box(s+'Boom_Socket',(134,b,-14),(135,25,25),dark,'frame',6)
 box(s+'Vertical_Fin',(800,b,57),(110,9,150),white,'frame',4)
 box(s+'Rudder',(871,b,63),(31,9,134),blue,'frame',3)
 box(s+'Fin_Cap',(800,b,138),(110,9,12),hot)
 for xx in [-140,140]:box(s+('Forward' if xx<0 else 'Aft')+'_Skid_Mount',(xx,51*i,-165),(30,14,27),dark,'cover')
 box(s+'Landing_Skid',(0,51*i,-179),(378,12,16),black,'cover',5)
 box(s+'Tilt_Arm',(-10,y,17),(248,32,32),dark,'frame',10)
 rod(s+'Tilt_Pivot',(-120,y-23,30),(-120,y+23,30),20,hot)
 rod(s+'Motor_Shaft',(-195,y,30),(-120,y,30),10)
 rod(s+'Cruise_Motor',(-219,y,30),(-180,y,30),19,black)
 prop(s+'Cruise_Propeller',-230,y,30,True)
 # indicative aileron hinge trace
 rod(s+'Aileron_Hinge',(178,535*i,12),(162,827*i,11),1.6,blue,'skin')
box('Horizontal_Stabilizer',(787,0,-18),(74,630,9),white,'frame',4)
box('Elevator',(837,0,-18),(26,605,8),blue,'frame',3)

with open('checks.txt','w') as f:
 for name in [n for n,c,g,v,t in meshes if g=='payload']:
  _,_,(x,y,z),(l,w,h),_=next(d for d in devices if d[0]==name)
  tool=block((x,y,z-125),(l,w,h+250))
  for n,c,g,v,t in meshes:
   if g=='cover' or n==name:continue
   assert tool.intersect(parts[n]).Volume()<.01,(name,n)
  print(name,'clear downward 250 mm',file=f)
 for n in ['Main_Battery_6S','KU5P_FPGA_Board','Rear_Lift_Motor','DC_DC_Power_Converter']:
  print(n,'to GNSS mm',parts[n].distance(parts['M10Q_5883_GNSS_Compass']),file=f)
 print('KU5P to converter mm',parts['KU5P_FPGA_Board'].distance(parts['DC_DC_Power_Converter']),file=f)
Path("mesh.json").write_text(json.dumps(meshes))
A.export('Osprey_A02.step')
assert cq.importers.importStep('Osprey_A02.step').val().isValid()
print(len(parts))
Path('viewer.html').write_text(Path('template').read_text().replace('THREELIB',Path('three.js').read_text()).replace('MODELJSON',json.dumps(meshes)))
