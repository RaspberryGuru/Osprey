set -e
python cmesh.py 0 C > C0.mesh.log
checkMesh -case C0 > C0/check 2>&1
grep 'Mesh OK' C0/check
simpleFoam -case C0 > C0/solve 2>&1
simpleFoam -case C0 -postProcess -func yPlus -latestTime > C0/yplus 2>&1
