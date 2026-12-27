# Run from the extracted results archive in an OpenFOAM v1912 shell.
# All volume fields go into a fresh subdirectory.
set -euo pipefail
test ! -e rerun
mkdir rerun
cp -r *.py *.sh env transientSettings native.stl voxel.stl rerun/
cd rerun
for n in 6 8 10; do
 bash mesh.sh native "$n"
 bash solve.sh "native$n"
 bash audit.sh "native$n"
done
python refine.py
ln -s native.stl adapt.stl
ln -s native.stl wide.stl
for s in adapt wide voxel;do
 bash mesh.sh "$s" 6
 bash solve.sh "${s}6"
 bash audit.sh "${s}6"
done
python stretch.py
checkMesh -case far6 >far6/check.log
bash solve.sh far6
bash audit.sh far6
for s in native6 native8;do bash order.sh "$s";done
bash audit.sh order6 order8
bash pilot.sh
python evaluate.py native6 native8 native10 adapt6 voxel6 far6 wide6 order6 order8
python checks.py native6 native8 native10 adapt6 voxel6 far6 wide6 order6 order8
