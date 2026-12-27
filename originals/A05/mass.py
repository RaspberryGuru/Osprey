from config import *
import numpy as np,csv
# label, mass g, centre mm, envelope mm, colour
devices=[
('Main_Battery_6S',940,(-96,0,-120),(188,80,80),'f28145'),
('DC_DC_Power_Converter',62,(-266,0,-115),(96,62,22),'ae5bb3'),
('Emergency_Battery',80,(-96,0,-57),(75,30,26),'ffbb35'),
('ELRS_Receiver',12,(-110,-66,-91),(40,17,15),'5d88c9'),
('Raspberry_Pi_5',90,(218,0,-64),(88,62,35),'009b90'),
('Matek_H743_WLITE_Flight_Controller',32,(74,0,-63),(50,40,20),'4a93d7'),
('KU5P_FPGA_Board',160,(218,0,-130),(164,116,48),'087e75'),
('Pi_Camera',22,(X,0,Z),(36,34,30),'23374a'),
('M10Q_5883_GNSS_Compass',16,(800,-315,161),(32,32,12),'ff733b')]
a=[(n,m,*p) for n,m,p,_,_ in devices]+[('Tilt_mechanism',49,X,12,Z+13),('Skid_extension',24 if belly else 0,0,0,-230),('Harness',125 if belly else 135,90,0,-80),('Fuselage_and_Skids',285,-12,0,-90),('Service_Trays',83,0,0,-115),('Tail',135,797,0,32),('Rear_Lift_Drive',130,530,0,0),('Rear_Crossbeam_and_Clamps',88,530,0,-18),('Saddle_Braces',36,115,0,-18),('Pod_Dock',78,110,0,-38),('Miscellaneous',130,90,0,-45)]
for i,s in [(-1,'Port'),(1,'Starboard')]:
 for n,m,x,y,z in [('Wing',240,109,414,4),('Spars',95,100,450,4),('Tail_Boom',50,480,315,-18),('Tilt_Drive',212,-92,475,26),('Servo',17,174,630,0)]:a.append((s+'_'+n,m,x,i*y,z))
m,*xyz=np.array([r[1:] for r in a]).T
G=np.average(xyz,axis=1,weights=m)
if __name__=='__main__':
 with open('components.csv','w') as f:csv.writer(f).writerows([['Assembly','grams','x_mm','y_mm','z_mm']]+a)
 print(m.sum(),G,(102.148-G[0])/226.815)
v=[('V_GNSS_Compass',16,800,0,266) if n.startswith('M10') else ('Inverted_V_Tail',mass,799,0,111) if n=='Tail' else (n,mass,x,y,z) for n,mass,x,y,z in a]
if __name__=='__main__':
 with open('V_components.csv','w') as f:csv.writer(f).writerows([['Assembly','grams','x_mm','y_mm','z_mm']]+v)
 for label,rows in [('H',a),('V',v)]:
  M,*xyz=np.array([r[1:] for r in rows]).T
  cen=np.average(xyz,axis=1,weights=M)
  print(label,M.sum(),cen,'IMU offset',np.linalg.norm(cen-[74,0,-63]))
