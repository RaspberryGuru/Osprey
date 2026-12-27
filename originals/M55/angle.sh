set -euo pipefail
angle=$1; d=angle$angle
test ! -e "$d"
if ! test -e angle.stl;then ln -s native.stl angle.stl;fi
python base.py angle "$angle" "$angle"
cp -r native6/constant/polyMesh "$d/constant/"
cp native6/{mesh,geometry,check}.log "$d/"
cp native6/system/{blockMeshDict,snappyHexMeshDict} "$d/system/"
bash solve.sh "$d"
python -c "from wall import wall;wall('$d',160,$angle)"
