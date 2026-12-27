from pathlib import Path
import numpy as np, time, re
def info(d):
 if not (d/'forces.log').exists():
    if not (d/'mesh.log').exists():return
    s=(d/'mesh.log').read_text()
    m=re.findall(r'^(?:Layer addition iteration .+|.* mesh : cells:.+|After refinement .+|Finished meshing .+|Detected \d+ illegal .+)',s,re.M)
    print(d, m[-1][:90] if m else 'building');return
 log=(d/'forces.log').read_text()
 if "\nEnd" in log:return
 try:
    from metrics import history
    z=history(d,False)
 except Exception:return
 v=z[:,1:]
 t=z[-1,0];dt=z[0,0]
 m=re.findall('ClockTime = ([0-9.]+)',log)
 c=float(m[-1]) if m else 0; base=float(re.search(r"Time = ([0-9.]+)",log)[1])-dt if "Time = " in log else 0
 end=float(re.search('endTime ([0-9.]+);',(d/'system/controlDict').read_text())[1])
 h=len(v)//2 if len(v)<40 else 20
 if not h:return
 a=v[-h:].mean(0)
 diff=(a-v[-2*h:-h].mean(0))/np.r_[abs(a[:2])/100,1]
 print(str(d),t,'of',end,'%.1fm'%((end-t)/max(dt,t-base)*c/60),np.round(a,5),np.round(diff,5),'ended' if '\nEnd' in log else '')
if __name__=='__main__':
 print(time.strftime('%H:%M:%S',time.gmtime()))
 for d in sorted(Path('.').glob('*')):
    if d.is_dir() and d.name not in ('old','failed-first-step'):info(d)
 print('RAM GB',round(int(Path('/sys/fs/cgroup/memory.current').read_text())/1e9,1))
