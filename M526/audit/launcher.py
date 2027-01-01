"""Exercise the branch for an Apple Silicon host without Blood, offline."""
from pathlib import Path
import os,tempfile,subprocess
root=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as td:
    bin=Path(td)
    commands={'uname':'case "$1" in -s) echo Darwin;; -m) echo arm64;; esac',
              'sysctl':'echo 0','xcrun':'exit 0','sw_vers':'echo 15.6',
              'blood':'echo missing','curl':'echo "$@"; exit 1'}
    for name,body in commands.items():
        file=bin/name
        file.write_text('#!/bin/sh\n'+body+'\n')
        file.chmod(0o700)
    env=dict(os.environ,PATH=td+':/usr/bin:/bin',TMPDIR=td)
    env.pop('os',None)
    for shell in [['sh'],['bash','--posix']]:
        p=subprocess.run([*shell,'run.sh'],cwd=root,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        assert p.returncode==1 and 'blood-0.0.28-macos-arm64.tar.gz' in p.stdout and 'Download failed' in p.stdout,p.stdout
        assert not list(bin.glob('osprey-mg.*'))
print('PASS · simulated Apple Silicon compiler download and cleanup')
