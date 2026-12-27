set -e
d=Order
mkdir -p $d
cp -r Wall1/system Wall1/constant "$d/"
mkdir -p "$d/0"
cp Wall1/600/{p,U,k,omega,nut,phi} "$d/0"
cp Wall1/grid.npy "$d/grid.npy"
cp Wall1.mesh.log "$d.mesh.log"
sed -i 's/div(phi,U) bounded Gauss upwind/div(phi,U) bounded Gauss linearUpwind grad(U)/' "$d/system/fvSchemes"
simpleFoam -case "$d" > "$d/solve" 2>&1
simpleFoam -case "$d" -postProcess -func yPlus -latestTime > "$d/yplus" 2>&1
