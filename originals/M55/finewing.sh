set -eu
n=$1
d=curve$n
mkdir "$d"
cp -r "native$n"/{constant,system} "$d/"
cp -r angle2/0 "$d/"
cp angle2/system/controlDict "$d/system/"
cp "native$n/mesh.log" "$d/"
python pitch.py "$d" 5.99 .025 3.42
source ./env
checkMesh -case "$d" >"$d/check.log"
checkMesh -case "$d" -allGeometry >"$d/geometry.log" || true
grep 'Mesh OK' "$d/check.log"
bash solve.sh "$d"
python -c "from wall import wall;wall('$d',160,2)"
