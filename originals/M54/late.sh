set -eu
for d in adapt6 order8 native10;do
 until grep -q '^End' "$d/yplus.log" 2>/dev/null;do sleep 15;done
 bash audit.sh "$d"
done
