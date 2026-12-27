import cadquery as cq, numpy as np,json,csv
from mass import *
from math import *
from pathlib import Path
A=cq.Assembly(name='Osprey_A07')
air=cq.Assembly(name='Flight_Module')
pod=cq.Assembly(name='Open_Top_Pod')
drop=60
seam=-84
spar_specs=[(74,7),(156,4)]
meshes=[];parts={}
white='e2ebf0';dark='23374a';blue='23617a';hot='ff733b';black='101f2a'
def add(n,s,c=white,group='frame'):
 if isinstance(s,cq.Workplane):s=s.val()
 lower=group in ('shell','bay','moving','cover')
 if not lower and group not in ('skin','roof'):s=s.translate((0,0,-drop))
 assert s.isValid() and s.Volume()>0,n
 print(n,flush=True);parts[n]=s
 (pod if lower else air).add(s,name=n,color=cq.Color(*[i/255 for i in bytes.fromhex(c)]))
 v,f=s.tessellate(.18,.13)
 meshes.append([n,c,group,[[round(a,3) for a in p.toTuple()] for p in v],f])
def box(n,pos,size,c=dark,g='frame',r=0):
 s=cq.Workplane().box(*size)
 if r:s=s.edges().fillet(r)
 add(n,s.translate(pos),c,g)
def rod(n,a,b,r,c=dark,g='frame'):
 d=cq.Vector(*b)-cq.Vector(*a)
 add(n,cq.Solid.makeCylinder(r,d.Length,cq.Vector(*a),d.normalized()),c,g)
# x, half breadth, crown, keel in mm
stations=[(-519,1,-111,-113),(-515,10,-102,-122),(-500,22,-90,-134),(-460,39,-75,-150),(-400,57,-58,-166),(-315,74,-43,-180),(-210,86,-34,-188),(-75,92,-30,-191),(65,92,-29,-191),(180,90,-31,-189),(262,86,-36,-182),(312,81,-45,-174),(369,67,-58,-159),(424,44,-75,-138),(464,19,-92,-118),(477,5,-101,-109)]
def cross(x,w,top,bot):
 edges=[]
 for j in range(4):
  pts=[]
  for t in np.linspace(pi*j/2,pi*(j+1)/2,19):
   u,v=cos(t),sin(t);f=(abs(u)**2.85+abs(v)**2.85)**(-1/2.85)
   pts.append(cq.Vector(x,w*u*f,(top+bot)/2+(top-bot)/2*v*f))
  edges.append(cq.Edge.makeSpline(pts))
 return cq.Wire.assembleEdges(edges)
def loft(sections):return cq.Solid.makeLoft(sections,False)
outer=loft([cross(*r) for r in stations])
inner=loft([cross(x,w-3,t-3,b+3) for x,w,t,b in stations[2:-1]])
assert outer.isValid() and inner.isValid()
def block(p,d):return cq.Workplane().box(*d).translate(p).val()
def bores(w):
 for x,r in spar_specs:
  w=w.cut(cq.Solid.makeCylinder(r+0.3,1551,(x,-775.5,4-drop),(0,1,0)))
 return w
roots=[]
def section(y):
 # smooth shoulder, chord extension and droop concentrated near the centre
 b=abs(y);u=min(1,b/290);k=(1-u*u)**4
 l=max(0,(b-774)/126)
 chord=260-70*b/900
 start=65-chord/4-320*k+118*l**3
 end=65+chord*.75+135*k-28*l**4
 a=radians(2*b/900)
 edges=[]
 for sign in (1,-1):
  pts=[]
  for t in np.linspace(0,pi,48):
   x=(1-cos(t))/2;p=.4 if x<.4 else .6
   m=.02*(1-((x-.4)/p)**2);theta=atan(.04*(.4-x)/p**2)
   h=sign*.6*(.2969*sqrt(x)-.126*x-.3516*x*x+.2843*x**3-.1036*x**4)
   X=start+(end-start)*(x-h*sin(theta))
   z=chord*(m+h*cos(theta))*(1-.68*l**4) + 40*l**2.35+(X-65)*tan(a)
   # Crown descends to meet the nose and boat-tail at the centreline
   z+=k*(-55*(1-x)**3-59*x**4+ (12 if sign>0 else -54)*sin(pi*x))-drop
   pts.append(cq.Vector(X,y,z))
  edges.append(cq.Edge.makeSpline(pts))
 return cq.Wire.assembleEdges(edges)
for i,side in [(-1,'Port_'),(1,'Starboard_')]:
 for j,ys in enumerate([[0,16,32,48,64,80,96,112,128,144,160,176,192,208,224,240,256,272,289,310],[310,442,610,730,774],[774,795,815,833],[833,845,860,870,882,893,900]]):
  w=loft([section(i*y) for y in ys])
  if j==0:
   roots.append(w)
  else:
   if j==1:w=bores(w)
   add(side+['','Wing','Wing_Accent','Curved_Tip'][j],w,[white,white,hot,dark][j],'skin')
print('Fusing roots into upper shell',flush=True)
# H60 sections extend below the seam. Split the complete exterior after integration.
union=outer.fuse(*roots)
assert union.isValid() and len(union.Solids())==1
hull=union.cut(inner)
assert hull.isValid() and len(hull.Solids())==1
bottom=hull.intersect(block((0,0,seam-200),(1200,2100,400)))
assert len(bottom.Solids())==1
print("tub width",bottom.BoundingBox().ylen,"highest point",bottom.BoundingBox().zmax,flush=True)
add('Open_Avionics_Tub',bottom,'b2c9d7','shell')
roof=bores(hull.intersect(block((0,0,seam+200),(1200,2100,400))))
print('roof',len(roof.Solids()),roof.BoundingBox().zmin,roof.isValid(),flush=True)
assert len(roof.Solids())==1 and roof.BoundingBox().zmin>=seam-.01
add('Wing_Centre_Bay_Roof',roof,white,'roof')
for n,gm,xyz,size,c in devices[:7]:box(n,xyz,size,c,'bay',2)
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
rod('Rear_Lift_Crossbeam',(530,-315,-18),(530,315,-18),11)
box('Rear_Motor_Clamp',(530,0,-13),(50,54,26),blue,'frame',4)
rod('Rear_Lift_Motor',(530,0,0),(530,0,35),18,black)
def prop(n,x,y,z,front):
 rod(n+'_Hub',(x-8,y,z) if front else (x,y,z-8),(x+8,y,z) if front else (x,y,z+8),12,hot)
 for i in [-1,1]:
  box(n+('_Blade_A' if i<0 else '_Blade_B'),(x,y+66*i,z),(5,122,18) if front else (18,122,5),black,'frame',2)
prop('Rear_Lift_Propeller',530,0,43,False)
for x,r in spar_specs:rod('Main_Carbon_Spar' if x==74 else 'Secondary_Carbon_Spar',(x,-775,4),(x,775,4),r,black,'spar')
for i in [-1,1]:
 s='Port_' if i<0 else 'Starboard_';y=475*i;b=315*i
 box(s+'Rear_Beam_Joint',(530,b,-18),(42,35,32),blue,'frame',4)
 rod(s+'Tail_Boom',(72,b,-18),(808,b,-18),8)
 box(s+'Boom_Socket',(134,b,-14),(135,25,25),dark,'frame',6)
 for xx in [-140,140]:box(s+('Forward' if xx<0 else 'Aft')+'_Skid_Mount',(xx,(84 if belly else 51)*i,-209 if belly else -185),(30,14,108 if belly else 27),dark,'cover')
 box(s+'Landing_Skid',(0,(84 if belly else 51)*i,-260 if belly else -199),(378,12,16),black,'cover',5)
 box(s+'Tilt_Arm',(-10,y,17),(248,32,32),dark,'frame',10)
 rod(s+'Tilt_Pivot',(-120,y-23,30),(-120,y+23,30),20,hot)
 rod(s+'Motor_Shaft',(-195,y,30),(-120,y,30),10)
 rod(s+'Cruise_Motor',(-219,y,30),(-180,y,30),19,black)
 prop(s+'Cruise_Propeller',-230,y,30,True)
 box(s+'Vertical_Fin',(800,b,57),(110,9,150),dark,'frame',4)
 box(s+'Rudder',(871,b,63),(31,9,134),blue,'frame',3)
box('Horizontal_Stabilizer',(787,0,-18),(74,630,9),white,'frame',4)
box('Elevator',(837,0,-18),(26,605,8),'a2bbc7','frame',3)
box('GNSS_Base',(800,-315,142),(40,38,20),dark,'frame',4)
box('GNSS_Compass',(800,-315,158),(32,32,12),hot,'frame',2)
Path('mesh.json').write_text(json.dumps(meshes,separators=(',',':')))
A.add(air);A.add(pod)
A.export('Osprey-A07.step')
check=cq.importers.importStep('Osprey-A07.step').val()
print('STEP',check.isValid(),len(check.Solids()),check.BoundingBox().ylen,flush=True)
spars=[parts[n] for n in ['Main_Carbon_Spar','Secondary_Carbon_Spar']]
assert check.isValid()
for n,*_ in devices[:7]:
 component=parts[n]
 out=component.cut(inner).Volume()
 clear=min(component.distance(k) for k in spars)
 print(n,'outside mm3',out,'spar gap mm',clear,flush=True)
 assert out<.001 and clear>0
print('OK',flush=True)
