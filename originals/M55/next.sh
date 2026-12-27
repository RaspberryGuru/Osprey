set -eu
d=$1; shift
until grep -q '^End' "$d/forces.log" 2>/dev/null;do sleep 10;done
sleep 12
"$@"
