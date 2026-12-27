import shutil,sys
from pathlib import Path
src,d=map(Path,sys.argv[1:3]);dt=float(sys.argv[3]);tmax=float(sys.argv[4])
assert not d.exists()
d.mkdir();(d/'0').mkdir()
shutil.copytree('transientSettings',d/'system')
for field in 'U p phi omega nut k'.split():shutil.copy(src/'160'/field,d/'0'/field)
for f in ['check.log','mesh.log']:shutil.copy(src/f,d/f)
shutil.copytree(src/'constant',d/'constant',ignore=shutil.ignore_patterns('triSurface','sets'))
p=d/'system/controlDict'
n=round(tmax/dt);assert abs(n*dt-tmax)<1e-10
p.write_text(p.read_text().replace('endTime 1; deltaT 0.002;',f'endTime {tmax}; deltaT {dt};').replace('writeInterval 250;',f'writeInterval {min(n,100)};').replace('runTimeModifiable false','runTimeModifiable true'))
p=d/'system/fvSchemes'
s=(src/'system/fvSchemes').read_text().replace('steadyState','Euler').replace('bounded Gauss','Gauss')
p.write_text(s)
if 'limitedLinearV' in s:
 p=d/'system/fvSolution'
 p.write_text(p.read_text()+'\nrelaxationFactors { equations { "U.*" 1.0; } }\n')
