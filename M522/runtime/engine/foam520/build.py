"""Build ospreySimpleFoam against OpenFOAM v1912.200626 (Debian label32 scalar64).
Usage: python3 build.py [openfoam_1912.200626.orig.tar.bz2]
"""
from pathlib import Path
import hashlib, os, subprocess, sys, tempfile, urllib.request

HERE = Path(__file__).resolve().parent
NAME = 'openfoam_1912.200626.orig.tar.bz2'
URL = 'https://deb.debian.org/debian/pool/main/o/openfoam/'+NAME
SHA = 'c75ca0f04cc4f49708296c1926cbde9d0138b3fef298fed54270dfe29e2df404'
SUBSETS = ['applications/solvers/incompressible/simpleFoam'] + [
    'src/'+part for part in (
    'OpenFOAM','finiteVolume','TurbulenceModels','OSspecific/POSIX',
    'transportModels','meshTools','sampling','fvOptions','dynamicMesh','fileFormats','surfMesh'
)]
def main():
    with tempfile.TemporaryDirectory(prefix='ospreyFoam-') as td:
        root=Path(td)
        if len(sys.argv)>1:
            archive=Path(sys.argv[1]).resolve()
        else:
            archive=root/NAME
            urllib.request.urlretrieve(URL,archive)
        if hashlib.sha256(archive.read_bytes()).hexdigest()!=SHA:
            raise ValueError('Unexpected OpenFOAM upstream hash')
        subprocess.run(['tar','-xjf',str(archive),'--strip-components=1','-C',td,'--wildcards',
                       *['*/'+name+'/*' for name in SUBSETS]],check=True)
        subprocess.run(['bash',str(HERE/'compile.sh'),td],check=True)
if __name__=='__main__':main()
