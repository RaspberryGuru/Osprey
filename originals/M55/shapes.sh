set -eu
bash next.sh angle2 bash wing.sh incidence 6 0 2 > incidence.log 2>&1 || cat incidence.log
bash wing.sh cambered 4.5 .02 2 > cambered.log 2>&1
