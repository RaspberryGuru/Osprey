set -e
d=Fit$1
python cmesh.py "$1" > "$d.mesh.log"
source ../M48/env
checkMesh -case "$d" > "$d/check" 2>&1
grep 'Mesh OK' "$d/check"
export LD_LIBRARY_PATH=/tmp/foam3/usr/lib:$LD_LIBRARY_PATH PATH=/tmp/foam3/usr/bin:$PATH
sed -i -e "s/relTol 0.1; smoother GaussSeidel/relTol 0.015; smoother DICGaussSeidel/" -e "s/fields {p 0.3;/fields {p 0.22;/" -e "s/U 0.7;/U 0.60;/" -e "/^solvers {/a\ Phi {solver GAMG; tolerance 1e-9; relTol 0.0; smoother DICGaussSeidel;}" "$d/system/fvSolution"
echo "potentialFlow { nNonOrthogonalCorrectors 4; }" >> "$d/system/fvSolution"
potentialFoam -case "$d" -initialiseUBCs -writephi > "$d/potential" 2>&1
simpleFoam -case "$d" > "$d/solve" 2>&1
tail -10 "$d/solve"
simpleFoam -case "$d" -postProcess -func yPlus -latestTime > "$d/yplus" 2>&1
