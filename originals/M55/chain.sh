set -eu
n=$1
bash grid.sh "$n"
python wall.py "native$n"
bash variant.sh "$n"
