set -euo pipefail
n=$1
src=native$n
d=limited$n
mkdir "$d"
cp -r "$src/system" "$src/constant" "$src/check.log" "$src/mesh.log" "$src/geometry.log" "$d/"
mkdir "$d/0"
latest=$(ls "$src"|grep -E "^[0-9]+$"|sort -n|tail -1)
cp "$src/$latest/"{p,U,k,omega,nut,phi} "$d/0"
sed -i 's/div(phi,U) bounded Gauss upwind/div(phi,U) bounded Gauss limitedLinearV 1/' "$d/system/fvSchemes"
sed -i 's/U 0.7; k 0.6; omega 0.6/U 0.55; k 0.5; omega 0.5/;s/p 0.3/p 0.22/' "$d/system/fvSolution"
sed -i "s/endTime 240;/endTime 160;/" "$d/system/controlDict"
bash solve.sh "$d"
python wall.py "$d"
