set -eu
source ./env
mkdir -p pilot6/0 pilot6/system
cp -r native6/constant native6/check.log native6/mesh.log native6/geometry.log pilot6/
cp native6/160/{U,p,k,omega,nut,phi} pilot6/0/
cp transientSettings/* pilot6/system
cd pilot6
export LD_LIBRARY_PATH=/tmp/foam3/usr/lib:$LD_LIBRARY_PATH
/tmp/foam3/usr/bin/pimpleFoam >forces.log 2>&1
grep -q '^End' forces.log
/tmp/foam3/usr/bin/pimpleFoam -postProcess -func yPlus -latestTime >yplus.log 2>&1
cd ..
python -c "from wall import wall;wall('pilot6',1)"
