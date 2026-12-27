set -e
d=Wall$1
python cmesh.py "$1" > "$d.mesh.log"
checkMesh -case "$d" > "$d/check" 2>&1
grep 'Mesh OK' "$d/check"
sed -i -e "s/relTol 0.1; smoother GaussSeidel/relTol 0.04; smoother DICGaussSeidel/" -e "s/fields {p 0.3;/fields {p 0.23;/" -e "s/U 0.7;/U 0.62;/" -e "/^solvers {/a\ Phi {solver GAMG; tolerance 1e-9; relTol 0.0; smoother DICGaussSeidel;}" "$d/system/fvSolution"
OPENBLAS_NUM_THREADS=1 PYTHONPATH= python warm.py "$d"
simpleFoam -case "$d" > "$d/solve" 2>&1
tail -10 "$d/solve"
simpleFoam -case "$d" -postProcess -func yPlus -latestTime > "$d/yplus" 2>&1
