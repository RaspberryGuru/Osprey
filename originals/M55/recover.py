from pathlib import Path
import shutil,sys
d=Path(sys.argv[1]); step=float(sys.argv[2])
assert (d/sys.argv[2]/'p').is_file()
z=d/'before-restart'
z.mkdir()
shutil.copy(d/'forces.log',z/'forces.log')
for p in list(d.glob('postProcessing/loads/*/coefficient.dat')):
    shutil.copy(p,z/(p.parent.name+'.dat'))
    if step==0:
        (d/'postProcessing').rename(z/'postProcessing')
        break
    p.write_text(''.join(l for l in p.read_text().splitlines(keepends=True) if l.startswith('#') or (len(l.split())==13 and float(l.split()[0])<=step)))
