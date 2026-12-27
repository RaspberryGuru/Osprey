set -eu
source ./env
export LD_LIBRARY_PATH=/tmp/foam3/usr/lib:$LD_LIBRARY_PATH
for d in "$@";do
 /tmp/foam3/usr/bin/pimpleFoam -case "$d" -postProcess -func CourantNo -latestTime >"$d/co.log" 2>&1
 python -c "from wall import wall;wall('$d',1)"
done
