set -euo pipefail
source ./env
python design.py "$2"
cd "$1$2"
blockMesh >block.log 2>&1
snappyHexMesh -overwrite >mesh.log 2>&1
checkMesh >check.log 2>&1
grep 'Mesh OK' check.log
grep -A5 '^    body' constant/polyMesh/boundary | grep -Eq 'nFaces +[1-9][0-9]{3,};'
checkMesh -allGeometry > geometry.log 2>&1 || true
