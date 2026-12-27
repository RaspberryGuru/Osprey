set -euo pipefail
source ./env
python unsteady.py "$@"
cd "$2"
export LD_LIBRARY_PATH=/tmp/foam3/usr/lib:$LD_LIBRARY_PATH
/tmp/foam3/usr/bin/pimpleFoam >forces.log 2>&1
grep -q '^End' forces.log
