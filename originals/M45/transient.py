from pathlib import Path
import sys,shutil
src=Path(sys.argv[1])
d=Path(sys.argv[2])
dt=float(sys.argv[3])
steps=int(sys.argv[4])
t=sys.argv[5]
d.mkdir()
for s in ['constant','system']:
 shutil.copytree(src/s,d/s)
shutil.copytree(src/t,d/'0')
shutil.copy(src/'check.log',d)
# Drop the SIMPLE time directory metadata on restart.
for p in (d/'0/uniform').rglob('time'):p.unlink()
f=d/'system/controlDict'
s=f.read_text().replace('simpleFoam','pimpleFoam').replace('endTime 320; deltaT 1;',f'endTime {dt*steps:.12g}; deltaT {dt:.12g};').replace('writeInterval 160;',f'writeInterval {steps};')
assert 'deltaT 1;' not in s
f.write_text(s+'\ntimeFormat general; timePrecision 10;\n')
f=d/'system/fvSchemes'
s=f.read_text().replace('steadyState','backward').replace('bounded Gauss upwind','Gauss upwind').replace('div(phi,U) Gauss upwind','div(phi,U) Gauss limitedLinearV 1')
f.write_text(s)
f=d/'system/fvSolution'
s=f.read_text().split('solvers')[0]+'''solvers {
 p {solver GAMG; tolerance 1e-7; relTol 0.05; smoother GaussSeidel;}
 pFinal { $p; relTol 0; }
 "(U|k|omega|UFinal|kFinal|omegaFinal)" {solver smoothSolver; smoother symGaussSeidel; tolerance 1e-8; relTol 0;}
}
PIMPLE {nOuterCorrectors 1; nCorrectors 2; nNonOrthogonalCorrectors 0; momentumPredictor yes;}
'''
f.write_text(s)
