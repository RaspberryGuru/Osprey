import numpy as np,csv
# label, mass g, centre mm, envelope mm, colour
devices=[
('Main_Battery_6S',940,(-96,0,-88),(188,80,80),'f28145'),
('DC_DC_Power_Converter',62,(-264,0,-79),(96,62,22),'ae5bb3'),
('Emergency_Battery',80,(-80,63,-77),(75,30,26),'ffbb35'),
('ELRS_Receiver',12,(-110,-63,-76),(40,17,15),'5d88c9'),
('Raspberry_Pi_5',90,(55,-43,-77),(88,62,35),'009b90'),
('Matek_H743_WLITE_Flight_Controller',32,(55,44,-72),(50,40,20),'4a93d7'),
('KU5P_FPGA_Board',160,(218,0,-82),(164,116,48),'087e75'),
('Pi_Camera',22,(-361,0,-124),(36,34,30),'23374a'),
('M10Q_5883_GNSS_Compass',16,(800,-315,161),(32,32,12),'ff733b')]
a=[(n,m,*p) for n,m,p,_,_ in devices]+[('Harness',90,90,0,-80),('Fuselage_and_Skids',285,-12,0,-90),('Service_Trays',55,0,0,-45),('Tail',135,797,0,32),('Rear_Lift_Drive',130,530,0,0),('Rear_Crossbeam_and_Clamps',88,530,0,-18),('Saddle_Braces',36,115,0,-18),('Miscellaneous',130,90,0,-45)]
for i,s in [(-1,'Port'),(1,'Starboard')]:
 for n,m,x,y,z in [('Wing',240,109,414,4),('Spars',95,100,450,4),('Tail_Boom',50,480,315,-18),('Tilt_Drive',212,-92,475,26),('Servo',17,174,630,0)]:a.append((s+'_'+n,m,x,i*y,z))
m,*xyz=np.array([r[1:] for r in a]).T
G=np.average(xyz,axis=1,weights=m)
if __name__=='__main__':
 with open('components.csv','w') as f:csv.writer(f).writerows([['Assembly','grams','x_mm','y_mm','z_mm']]+a)
 print(m.sum(),G,(102.148-G[0])/226.815)
