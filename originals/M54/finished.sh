set -e
for i in pilot6 native10 order8;do until test -s "$i/wall.npz";do sleep 10;done;done
sleep 3
bash review.sh
cat pilot.json
cat quality.csv
cut -d, -f1-11 runs.csv
python pack.py
