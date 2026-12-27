set -euo pipefail
src=$1
d="order${src#native}"
mkdir "$d"
cp -r "$src/system" "$src/constant" "$src/check.log" "$src/mesh.log" "$d/"
mkdir "$d/0"
cp "$src/160/"{p,U,k,omega,nut,phi} "$d/0"
sed -i 's/div(phi,U) bounded Gauss upwind/div(phi,U) bounded Gauss linearUpwind grad(U)/' "$d/system/fvSchemes"
bash solve.sh "$d"
