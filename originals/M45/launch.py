"""Prepare one finite-duration CPU job. No submission or resource purchase."""
from pathlib import Path
import sys,subprocess
if len(sys.argv)!=6:
 raise SystemExit('python launch.py Round8 new_directory dt_us number_of_passes ranks')
_,case,name,us,passes,n=sys.argv
assert Path(case,'320','U').is_file()
assert not Path(name).exists()
dt=float(us)*1e-6
assert 0<dt<=4.01e-5 and float(passes)>0 and int(n)>=2
window=1.35/14
steps=round(window*float(passes)/dt)
assert steps>=20
subprocess.run([sys.executable,'transient.py',case,name,str(dt),str(steps),'320'],check=True)
f=Path(name,'system','controlDict')
f.write_text(f.read_text().replace(f'writeInterval {steps};',f'writeInterval {min(steps,round(window/dt/5))};'))
print('Steps:',steps,' seconds:',steps*dt,' command: bash parallel',name,n)
