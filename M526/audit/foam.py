"""Prepare isolated one-step OpenFOAM replays with the archived disk solver.
Supply the validated M522 job directory, new output directory and executable.
The OpenFOAM v1912 library environment must already be configured.
"""
from pathlib import Path
import re,sys,subprocess,shutil
job,out,exe=[Path(arg).resolve() for arg in sys.argv[1:]]
out.mkdir(exist_ok=True,parents=True)
for name in ('foam','off','tight-foam','tight-off'):
    dest=out/name
    dest.mkdir()
    for folder in ['0','constant','system']:
        shutil.copytree(job/'case'/folder,dest/folder)
    ctl=dest/'system/controlDict'
    ctl.write_text(ctl.read_text().replace('endTime 320','endTime 1').replace('writeInterval 320','writeInterval 1'))
    if name.endswith('off'):
        src=dest/'constant/diskAcceleration'
        data=src.read_bytes()
        head=re.search(rb'List<vector>\s+450532\s*\(',data[:2048]).end()
        assert data[head+450532*24:][:1]==b')'
        src.write_bytes(data[:head]+bytes(450532*24)+data[head+450532*24:])
    if name.startswith('tight'):
        fv=dest/'system/fvSolution'
        old='tolerance 1e-7; relTol 0.01'
        assert old in fv.read_text()
        fv.write_text(fv.read_text().replace(old,'tolerance 1e-10; relTol 1e-7'))
    log=out/('ref.log' if name=='foam' else name+'.log')
    with log.open('w') as f:
        subprocess.run([str(exe)],cwd=dest,stdout=f,stderr=subprocess.STDOUT,check=True)
    assert (dest/'1/p').is_file()
