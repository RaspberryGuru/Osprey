set -eu
d=$1; inc=$2; camber=$3; a=$4
mkdir "$d"
cp -r "angle$a"/{0,system,constant} "$d/"
python pitch.py "$d" "$inc" "$camber" "${5:-0}"
source ./env
checkMesh -case "$d" >"$d/check.log"
checkMesh -case "$d" -allGeometry >"$d/geometry.log" || true
grep 'Mesh OK' "$d/check.log"
bash solve.sh "$d"
python -c "from wall import wall;wall('$d',160,$a)"
