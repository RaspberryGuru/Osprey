set -eu
for name in angle2 native6 curve; do
 python pressure.py "$name" "$name.png" "M5.5  •  N6  /  $name"
done
