set -eu
until grep -q '^End' native6/yplus.log 2>/dev/null;do sleep 20;done
python wall.py native6
bash grid.sh 10
