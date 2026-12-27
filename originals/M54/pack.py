import zipfile
from pathlib import Path
base=Path('.')
out=Path('/workspace/Osprey-M54.zip')
files='''Osprey-M54.html A07-M54.step A07.brep native.npz native.stl voxel.stl build.log full.log verify_step.log skin.log native.check
README.md model.py config.py mass.py build.py skin.py full.py verify_step.py base.py case.py mesh.sh solve.sh audit.sh order.sh pilot.sh
review.sh replay.sh wall.py sections.py figures.py evaluate.py stretch.py checks.py regions.py report.py refine.py
marks.csv zones.json pilot.json profiles.csv runs.csv regions.csv probes.csv quality.csv prior/wall.npz'''.split()
with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=4) as z:
 def add(f):
    f=Path(f)
    if f.name in ('pilot.sh','solve.sh'):
        src=f.read_text().replace('export LD_LIBRARY_PATH=/tmp/foam3/usr/lib:$LD_LIBRARY_PATH\n','').replace('/tmp/foam3/usr/bin/','')
        z.writestr(str(f),src)
    else:z.write(f)
 z.writestr('env','''# Inherit an initialized OpenFOAM v1912 shell
: "${WM_PROJECT_DIR:?Source the OpenFOAM environment first}"
export OPENBLAS_NUM_THREADS=1
''')
 for f in files:add(f)
 for f in Path('transientSettings').glob('*'):add(f)
 for name in 'native6 native8 native10 adapt6 voxel6 far6 wide6 order6 order8 pilot6'.split():
    folder=Path(name)
    for f in ('wall.npz','mesh.log','check.log','geometry.log','forces.log','yplus.log'):add(folder/f)
    for glob in ['system/*','0/*','constant/*Properties','postProcessing/loads/*/coefficient.dat','postProcessing/yPlus/*/yPlus.dat']:
        for f in folder.glob(glob):
            if f.is_file():add(f)
with zipfile.ZipFile(out) as z:
 print(out.stat().st_size,len(z.namelist()))
 assert z.testzip() is None and len(set(z.namelist()))==len(z.namelist())
