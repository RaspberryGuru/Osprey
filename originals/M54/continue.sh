set -euo pipefail
until grep -q '^End' native6/yplus.log 2>/dev/null; do
 if grep -qE 'Failed [0-9]+ mesh checks|FATAL' native6/{check,mesh,forces}.log 2>/dev/null;then exit 1;fi
 sleep 10
done
python wall.py native6
python refine.py
ln -sf native.stl adapt.stl
bash order.sh native6 >order6.log 2>&1 &
pid=$!
bash mesh.sh adapt 6 && bash solve.sh adapt6
wait $pid
