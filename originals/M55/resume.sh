set -euo pipefail
d=$1
source ./env
export LD_LIBRARY_PATH=/tmp/foam3/usr/lib:$LD_LIBRARY_PATH
case "$d" in
native12|matched10)
 bash solve.sh "$d"
 if [[ $d == matched10 ]];then python -c "from wall import wall;wall('matched10',160,2)";else python wall.py native12; fi;;
flow8|refine6)
 (cd "$d"; /tmp/foam3/usr/bin/pimpleFoam >forces.log 2>&1;grep -q '^End' forces.log)
 bash fields.sh "$d";;
esac
