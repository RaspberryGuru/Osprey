import cadquery as cq, numpy as np,json,csv
from mass import *
from math import *
from pathlib import Path
A=cq.Assembly(name='Osprey_A04')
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
def block(p,d):return cq.Workplane().box(*d).translate(p).val()
def cyl(x,y,z,r,h):return cq.Solid.makeCylinder(r,h,(x,y,z))
outer=cq.Solid.makeLoft([pod(*p) for p in [(-460,16,16,-106),(-445,100,90,-106),(-421,155,132,-108),(-395,187,153,-109),(-373,202,160,-110),(317,202,160,-110),(340,174,139,-106),(365,96,83,-98),(380,24,24,-94)]],True)
hole=cyl(X,-30,-210,6,45) if belly else block((-455,0,-171),(120,210,100))
shell=outer.cut(block((-28,0,-70),(672,176,204))).cut(hole)
add('Detachable_Pod',shell,blue,'shell')
lid=block((-28,0,-34),(671,175,8))
saddle=block((112,0,-18),(166,220,24))
for i in [-1,1]:saddle=saddle.cut(block((102,i*73,-25),(32,22,10)))
add('Wing_Saddle',saddle,dark,'dock')
for side,i in [('Port',-1),('Starboard',1)]:
 for x,station in [(46,'Front'),(173,'Rear')]:
  n=side+'_'+station
  pin=cq.Solid.makeCylinder(4,23,(x,i*101,-51),(0,i,0))
  bore=cq.Solid.makeCylinder(4.3,33,(x,i*93,-51),(0,i,0))
  add(n+'_Pod_Lug',block((x,i*106,-51),(24,10,26)).cut(bore),dark,'shell')
  add(n+'_Dock_Cheek',block((x,i*117,-39),(26,11,52)).cut(bore),dark,'dock')
  box(n+'_Dock_Bridge',(x,i*109,-18),(26,20,12),dark,'dock')
  add(n+'_Retaining_Pin',pin,hot,'pin')
  rod(n+'_Pin_Head',(x,i*124,-51),(x,i*130,-51),8,hot,'pin')
 for x in [-352,-10,296]:
  box(side+'_Lid_Catch_'+str(x+360),(x,i*88,-34),(10,19,6),hot,'lid')
for j,i in [('Power',1),('Signals',-1)]:
 p=(102,i*73,-36)
 lid=lid.cut(block(p,(32,22,20)))
 box(j+'_Dock_Pod_Half',p,(31,21,12),hot if i==1 else '419edc','bay')
 box(j+'_Dock_Wing_Half',(102,i*73,-25),(31,21,10),dark,'dock')
add('Top_Access_Lid',lid,white,'lid')
for n,gm,(x,y,z),(l,w,h),c in devices[:-1]:
 if n=='Pi_Camera':continue
 g='upper' if n in ['Emergency_Battery','Raspberry_Pi_5'] else 'bay'
 box(n,(x,y,z),(l,w,h),c,g,2)
 base=z-h/2
 if n=='Pi_Camera':add('Camera_Cradle',block((x,y,base-2),(40,38,4)).cut(hole),dark,g)
 else:box(n+'_Tray',(x,y,base-2),(l+4,w+4,4),dark,g,1)
 if g=='upper':
  width=51 if x<0 else 66
  for i,label in [(-1,'Port'),(1,'Starboard')]:
   box(n+'_'+label+'_Bridge',(x,i*width/2,base-3),(12,width,6),dark,g)
   rod(n+'_'+label+'_Support',(x,i*width,-172),(x,i*width,base-3),3,black,'bay')
 elif base-4>-172:
  for i,label in [(-1,'Port'),(1,'Starboard')]:
   rod(n+'_'+label+'_Standoff',(x,y+i*(w/2-5),-172),(x,y+i*(w/2-5),base-4),3,dark,'bay')
seat=-190 if belly else -121
box('Camera_Base',(X,0,seat-3),(42,106,6),dark,'bay',2)
for i,k in [(-1,'Port'),(1,'Starboard')]:
 box(k+'_Yoke',(X,i*30,(Z+seat)/2),(20,8,seat-Z+16),blue,'bay',3)
 rod(k+'_Bearing',(X,i*22,Z),(X,i*36,Z),7,hot,'bay')
box('Tilt_Servo',(X,45,Z+6),(25,21,26),dark,'bay',3)
rod('Angle_Sensor',(X,-36,Z),(X,-39,Z),9,hot,'bay')
rod('Pi_Camera_Drum',(X,-22,Z),(X,22,Z),22,dark,'moving')
rod('Lens_Bezel',(X-21,0,Z),(X-29,0,Z),13,hot,'moving')
rod('Lens_Glass',(X-29,0,Z),(X-31,0,Z),10,'246cb6','moving')
box('Power_Bay_Divider',(-207,0,-105),(3,114,132),dark,'bay')
rod('Pitot_Tube',(-418,43,-74),(-528,43,-74),2,dark,'shell')
box('Airspeed_Sensor',(-340,51,-90),(33,24,18),blue,'bay')
box('Power_Distribution',(12,56,-93),(34,36,20),hot,'bay')
box('Emergency_Changeover',(12,0,-109),(31,25,14),dark,'bay')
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
 for xx in [-140,140]:box(s+('Forward' if xx<0 else 'Aft')+'_Skid_Mount',(xx,(84 if belly else 51)*i,-220 if belly else -185),(30,14,86 if belly else 27),dark,'cover')
 box(s+'Landing_Skid',(0,(84 if belly else 51)*i,-260 if belly else -199),(378,12,16),black,'cover',5)
 box(s+'Tilt_Arm',(-10,y,17),(248,32,32),dark,'frame',10)
 rod(s+'Tilt_Pivot',(-120,y-23,30),(-120,y+23,30),20,hot)
 rod(s+'Motor_Shaft',(-195,y,30),(-120,y,30),10)
 rod(s+'Cruise_Motor',(-219,y,30),(-180,y,30),19,black)
 prop(s+'Cruise_Propeller',-230,y,30,True)
 # indicative aileron hinge trace
 rod(s+'Aileron_Hinge',(178,535*i,12),(162,827*i,11),1.6,blue,'skin')
common=list(meshes)
for tail in ['H','V']:
 A=cq.Assembly(name='Osprey_A04_'+tail)
 for n,c,g,*_ in common:A.add(parts[n],name=n,color=cq.Color(*[i/255 for i in bytes.fromhex(c)]))
 for i,s in [(-1,'Port_'),(1,'Starboard_')]:
  b=i*315
  if tail=='H':
   box(s+'Vertical_Fin',(800,b,57),(110,9,150),white,'H',4)
   box(s+'Rudder',(871,b,63),(31,9,134),blue,'H',3)
  else:
   # Trim the two panel ends at the central vertical plane
   for k,x,w,c in [('Panel',783,90,white),('Ruddervator',844,32,blue)]:
    v=block((x,0,0),(w,hypot(315,258)+16,10)).rotate((0,0,0),(1,0,0),-i*degrees(atan2(258,315))).translate((0,b/2,111))
    add(s+'Inverted_V_'+k,v.intersect(block((800,b/2,110),(210,315,400))),c,'V')
 if tail=='H':
  box('Horizontal_Stabilizer',(787,0,-18),(74,630,9),white,'H',4)
  box('Elevator',(837,0,-18),(26,605,8),blue,'H',3)
  y,z=-315,132
 else:y,z=0,240
 box(tail+'_GNSS_Base',(800,y,z+10),(40,38,20),dark,tail)
 box(tail+'_GNSS_Compass',(800,y,z+26),(32,32,12),hot,tail,2)
 file='Osprey_A04_'+tail+'.step'
 A.export(file)
 assert cq.importers.importStep(file).val().isValid()
 print(file,len(A.children))
Path('mesh.json').write_text(json.dumps(meshes))
for label,groups in [('Closed_Pod',{'moving','shell','cover','bay','upper','lid'}),('Open_Pod',{'moving','shell','cover','bay','upper'})]:
 asm=cq.Assembly(name=label)
 for n,c,g,*_ in common:
  if g in groups:asm.add(parts[n],name=n,color=cq.Color(*[i/255 for i in bytes.fromhex(c)]))
 asm.export(label+'.step')
 assert cq.importers.importStep(label+'.step').val().isValid()
# Straight down release with pins withdrawn. Check selected positions.
for n,_,g,*_ in common:
 if g not in {'moving','shell','lid','bay','upper','cover'}:continue
 for k,_,kg,*_ in common:
  if kg not in {'dock','frame','skin'}:continue
  b=parts[k].BoundingBox();a=parts[n].BoundingBox()
  if a.xmax<b.xmin or b.xmax<a.xmin or a.ymax<b.ymin or b.ymax<a.ymin or a.zmax<b.zmin+.001:continue
  for dz in [0,-5,-20,-50,-100,-200]:
   vol=parts[n].translate((0,0,dz)).intersect(parts[k]).Volume()
   if vol>.01:print('Overlap',n,k,dz,vol)
