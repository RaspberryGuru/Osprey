"""Patch pinned upstream sources in a disposable source tree."""
from pathlib import Path
import sys
root = Path(sys.argv[1]).resolve()
solver = root/'applications/solvers/incompressible/simpleFoam'
for name in ['OpenFOAM','OSspecific/POSIX','finiteVolume','meshTools','sampling','TurbulenceModels/turbulenceModels','TurbulenceModels/incompressible']:
    path = root/'src'/name
    ln = path/'lnInclude'
    ln.mkdir(exist_ok=True)
    for f in path.rglob('*'):
        if 'lnInclude' in f.parts or f.suffix not in ['.H','.C','.h','.c','.I','.T','.Hxx','.cxx','.Cver'] or f.is_dir():continue
        if (ln/f.name).exists():continue
        (ln/f.name).symlink_to(f)
def edit(filename, old, new):
    f = solver/filename
    text = f.read_text()
    if new in text:return
    if text.count(old)!=1:raise ValueError('Unexpected upstream '+filename)
    f.write_text(text.replace(old,new))
edit('simpleFoam.C','    turbulence->validate();','''    turbulence->validate();

    // Osprey M5.18.3. Prescribed per-cell force divided by density and cell volume.
    const volVectorField diskAcceleration
    (
        IOobject
        (
            "diskAcceleration", runTime.constant(), mesh,
            IOobject::MUST_READ, IOobject::NO_WRITE
        ),
        mesh
    );
    if (diskAcceleration.dimensions() != dimAcceleration)
    {
        FatalErrorInFunction << "Expected diskAcceleration in m/s^2" << exit(FatalError);
    }
    Info<< "Disk acceleration integral (m4/s2) = "
        << fvc::domainIntegrate(diskAcceleration).value() << endl;
''')
edit('UEqn.H','        fvOptions(U)','        fvOptions(U) + diskAcceleration')
