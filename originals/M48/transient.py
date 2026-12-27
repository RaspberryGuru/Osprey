from pathlib import Path
import shutil,sys
src=Path(sys.argv[1]); d=Path(sys.argv[2]);steps=int(sys.argv[3])
d.mkdir()
for p in ('constant','system'):shutil.copytree(src/p,d/p)
shutil.copy(src/'check.log',d)
(d/'0').mkdir()
for field in ['U','p','phi','k','nut','omega']:shutil.copy(src/'80'/field,d/'0'/field)
p=d/'system/controlDict'
p.write_text(p.read_text().replace('simpleFoam','pimpleFoam').replace('endTime 80; deltaT 1;',f'endTime 1; deltaT {1/steps:.14g};').replace('writeInterval 80;',f'writeInterval {steps//2};')+'\ntimeFormat general; timePrecision 10;\n')
p=d/'system/fvSchemes'
p.write_text(p.read_text().replace('steadyState','Euler').replace('bounded Gauss upwind','Gauss upwind'))
p=d/'system/fvSolution'
p.write_text(p.read_text().split('solvers')[0]+'''solvers {
 p {solver GAMG; tolerance 1e-7; relTol 0.05; smoother GaussSeidel;}
 pFinal { $p; relTol 0.02; }
 "(U|k|omega|UFinal|kFinal|omegaFinal)" {solver smoothSolver; smoother symGaussSeidel; tolerance 1e-8; relTol 0.05;}
}
PIMPLE {nOuterCorrectors 1; nCorrectors 2; nNonOrthogonalCorrectors 0; momentumPredictor yes;}
''')
