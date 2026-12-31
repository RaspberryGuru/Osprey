"""1D slip-duct momentum jump, plus stock vs zero-source field replay."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess, re, shutil, os
import numpy as np
solver = Path(os.environ.get('OSPREY_SOLVER', Path(__file__).resolve().parent/'ospreySimpleFoam')).absolute()
def run(case, cmd):
    p=subprocess.run([str(cmd)],cwd=case,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    if p.returncode:raise RuntimeError(p.stdout[-2400:])
    return p.stdout
def write(case, path, body, kind='dictionary'):
    dest=case/path
    dest.parent.mkdir(exist_ok=True,parents=True)
    dest.write_text('FoamFile\n{ version 2.0; format ascii; class '+kind+'; object '+dest.name+'; }\n'+body+'\n')
def prepare(c,sign):
    write(c,'system/controlDict','''
application simpleFoam;
startFrom startTime; startTime 0; stopAt endTime; endTime 90; deltaT 1;
writeControl timeStep; writeInterval 90; purgeWrite 0; writeFormat ascii;
writePrecision 14; runTimeModifiable false;''')
    write(c,'system/blockMeshDict','''
scale 1;
vertices ((0 0 0)(1 0 0)(1 .25 0)(0 .25 0)(0 0 .25)(1 0 .25)(1 .25 .25)(0 .25 .25));
blocks (hex (0 1 2 3 4 5 6 7) (64 4 4) simpleGrading (1 1 1)); edges ();
boundary (
inlet {type patch; faces ((0 4 7 3));}
outlet {type patch; faces ((1 2 6 5));}
walls {type wall; faces ((4 5 6 7)(3 7 6 2)(0 1 5 4)(0 3 2 1));}
);''')
    write(c,'system/fvSchemes','''
ddtSchemes {default steadyState;}
gradSchemes {default Gauss linear;}
divSchemes {default none; div(phi,U) bounded Gauss upwind; div((nuEff*dev2(T(grad(U))))) Gauss linear;}
laplacianSchemes {default Gauss linear corrected;}
interpolationSchemes {default linear;}
snGradSchemes {default corrected;}''')
    write(c,'system/fvSolution','''
solvers {
 p {solver PCG; preconditioner DIC; tolerance 1e-11; relTol 0.001;}
 U {solver smoothSolver; smoother symGaussSeidel; tolerance 1e-11; relTol 0.001;}
}
SIMPLE {nNonOrthogonalCorrectors 0;}
relaxationFactors {fields {p 0.3;} equations {U 0.7;}}''')
    write(c,'constant/transportProperties','transportModel Newtonian; nu [0 2 -1 0 0 0 0] 1.51e-5;')
    write(c,'constant/turbulenceProperties','simulationType laminar;')
    write(c,'0/U','''dimensions [0 1 -1 0 0 0 0]; internalField uniform (15 0 0);
boundaryField { inlet {type fixedValue; value uniform (15 0 0);} outlet {type zeroGradient;} walls {type slip;} }''','volVectorField')
    write(c,'0/p','''dimensions [0 2 -2 0 0 0 0]; internalField uniform 0;
boundaryField { inlet {type zeroGradient;} outlet {type fixedValue; value uniform 0;} walls {type zeroGradient;} }''','volScalarField')
    rows=['(%d 0 0)'%(sign*16 if 28<=i%64<36 else 0) for i in range(1024)]
    write(c,'constant/diskAcceleration','''dimensions [0 1 -2 0 0 0 0]; internalField nonuniform List<vector> 1024
(
'''+'\n'.join(rows)+'''
);
boundaryField { ".*" {type zeroGradient;} }''','volVectorField')
    run(c,'blockMesh')
def field(path):
    s=path.read_text()
    b=s.split('internalField')[1].split(';')[0]
    a=b.split('1024',1)[1] if 'nonuniform' in b else b.split('uniform')[1]
    raw=np.fromstring(a.replace('(',' ').replace(')',' '),sep=' ')
    n=1 if path.name=='p' else 3
    if len(raw)==n:raw=np.tile(raw,1024)
    return raw.reshape(-1,64,n)
def main():
    with TemporaryDirectory() as td:
        d=Path(td)
        prepare(d/'zero',0)
        shutil.copytree(d/'zero',d/'stock')
        run(d/'stock','simpleFoam')
        run(d/'zero',solver)
        for fieldname in ['p','U']:
            assert (d/'zero'/'90'/fieldname).read_bytes()==(d/'stock'/'90'/fieldname).read_bytes()
        print('Stock vs zero-force p and U files byte-identical.')
        for sign in (1,-1):
            c=d/str(sign)
            prepare(c,sign)
            log=run(c,solver)
            p=field(c/'90/p')
            u=field(c/'90/U')
            dp=p[:,49:55].mean()-p[:,9:15].mean()
            err=np.max(np.abs(u-[15,0,0]))
            print(next(s for s in log.splitlines() if 'Disk acceleration integral' in s))
            print(f'Pressure jump {dp:.8f} m²/s², target {sign*2:+d}, peak velocity error {err:.3g} m/s')
            assert abs(dp-sign*2)<.002 and err<.003
if __name__=='__main__':main()
