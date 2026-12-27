set -euo pipefail
bash mesh.sh native "$1"
bash solve.sh "native$1"
