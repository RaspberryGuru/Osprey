set -euo pipefail
source ./env
cd "$1"
grep -q 'Mesh OK' check.log
export LD_LIBRARY_PATH=/tmp/foam3/usr/lib:$LD_LIBRARY_PATH
/tmp/foam3/usr/bin/simpleFoam >forces.log 2>&1
grep -q '^End' forces.log
/tmp/foam3/usr/bin/simpleFoam -postProcess -func yPlus -latestTime >yplus.log 2>&1
tail -5 yplus.log
