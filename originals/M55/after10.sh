set -eu
until grep -q '^End' native10/yplus.log; do sleep 15; done
python -c "from wall import wall;wall('native10',240)"
bash variant.sh 10
