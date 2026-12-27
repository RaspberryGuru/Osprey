set -eu
for d in native6 voxel6 wide6 far6 order6 native8;do
 until grep -q '^End' "$d/yplus.log" 2>/dev/null;do sleep 20;done
 if [ "$d" = native8 ];then bash order.sh native8 >order8.log 2>&1 & fi
 bash audit.sh "$d"
done
wait
