import numpy as np,subprocess
from evaluate import check
def run(f,wing,camb,tail):
 print(f, wing,camb,tail,flush=True)
 subprocess.run(['bash','wing.sh',f,str(wing),str(camb*.01),'2',str(tail)],check=True)
def reg(names):
 y=[check(i) for i in names]
 return np.array([[a['lift_N'],a['Cm']] for a in y])
if __name__=='__main__':
 b=np.linalg.solve([[1,0,0,0],[1,6,0,0],[1,4.5,2,0],[1,7.5,0,3]],reg(['angle2','incidence','cambered','balance']))
 print(b)
 for name,dc in [('curve',2.5),('flat',0)]:
    i,t=np.linalg.solve(b[[1,3]].T,[37.33,0]-b[0]-dc*b[2])
    run(name,round(i,2),dc,round(t,2))
