import numpy as np
# g and mm, x aft, y span, z up from root LE
def items(S=.405,b=1.8,y=475,batt=-110):
 a=[('pack',940,batt,0,-78),('Pi',90,40,0,-62),('KU5P',160,187,0,-85),('FC',32,42,0,-121),('camera',22,-270,0,-135),('backup',80,42,0,-94),('power_rx_wiring',180,90,0,-80),('pod_skids',265,10,0,-90),('tail',135,797,0,32),('rear_motor',130,530,0,0),('spine',55,402,0,-53),('misc',130,90,0,-45)]
 for i in [-1,1]:
  a.extend([('wing',480*S/.405/2,109,i*b*230,4),('spars',95*b/1.8,100,i*b*250,4),('boom',50,480,i*315,-18),('tilt_drive',212,-92,i*y,26),('servo',17,174,i*630,0)])
 return a

def cg(a):
 m,*xyz=np.array([r[1:] for r in a]).T
 return m.sum(),np.average(xyz,axis=1,weights=m)
if __name__=='__main__': print(cg(items()))
