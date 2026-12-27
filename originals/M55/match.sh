set -eu
d=matched10
mkdir -p "$d/0"
cp -r native10/{constant,system} "$d/"
cp curve10/160/{p,U,k,omega,nut,phi} "$d/0/"
cp native10/mesh.log "$d/"
cp angle2/system/controlDict "$d/system/"
python pitch.py "$d" 6.16 .025 3.03
source ./env
checkMesh -case "$d" >"$d/check.log"
checkMesh -case "$d" -allGeometry >"$d/geometry.log" || true
grep 'Mesh OK' "$d/check.log"
bash solve.sh "$d"
python -c "from wall import wall;wall('$d',160,2)"
