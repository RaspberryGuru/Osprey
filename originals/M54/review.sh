set -eu
cases='native6 native8 native10 adapt6 voxel6 far6 wide6 order6 order8'
python evaluate.py $cases >evaluation.log
python checks.py $cases
python regions.py $cases
python figures.py $cases >surface_stats.log
python report.py
