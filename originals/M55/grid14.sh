set -eu
until grep -q '^End' limited10/yplus.log 2>/dev/null;do sleep 20;done
# Avoid memory overlap with the two largest current solves at layer addition.
until [ "$(awk '/^anon /{print $2}' /sys/fs/cgroup/memory.stat)" -lt 6650000000 ];do sleep 30;done
bash grid.sh 14
python wall.py native14
