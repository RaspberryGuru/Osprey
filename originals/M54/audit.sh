set -eu
source ./env
for d in "$@";do
 if ! test -f "$d/geometry.log";then
    if [[ "$d" = order* ]];then cp "native${d#order}/geometry.log" "$d/geometry.log"
    else checkMesh -case "$d" -allGeometry >"$d/geometry.log" 2>&1 || echo "Check $d";fi
 fi
 python wall.py "$d"
done
