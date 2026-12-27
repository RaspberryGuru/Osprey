set -euo pipefail
source ./env
until grep -q '^End' native12/yplus.log 2>/dev/null;do sleep 30;done
until [ "$(awk '/^anon /{print $2}' /sys/fs/cgroup/memory.stat)" -lt 5400000000 ];do sleep 30;done
cd native14
cp system/snappyHexMeshDict system/original
mv mesh.log before-layer.log
sed -i 's/castellatedMesh true; snap true;/castellatedMesh false; snap false;/' system/snappyHexMeshDict
checkMesh >snap.log 2>&1
grep 'Mesh OK' snap.log
snappyHexMesh -overwrite >mesh.log 2>&1
grep 'Layer mesh : cells:' mesh.log
checkMesh >check.log 2>&1
grep 'Mesh OK' check.log
checkMesh -allGeometry >geometry.log 2>&1 || true
cd ..
bash solve.sh native14
python wall.py native14
