#!/bin/bash
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
root=$(realpath "$1")
search=${LD_LIBRARY_PATH:-/usr/lib}
libs=${FOAM_LIBBIN:-${search%%:*}}
libs=$(realpath "$libs")
test -f "$libs/libfiniteVolume.so"
python3 "$here/patch.py" "$root"
cd "$root/src"
g++ -std=c++14 -O2 -w -pthread -DOPENFOAM=1912 -DWM_DP -DWM_LABEL_SIZE=32 -DNoRepository \
  -I../applications/solvers/incompressible/simpleFoam -IfiniteVolume/lnInclude -ImeshTools/lnInclude -Isampling/lnInclude \
  -ITurbulenceModels/turbulenceModels/lnInclude -ITurbulenceModels/incompressible/lnInclude \
  -ItransportModels -ItransportModels/incompressible/singlePhaseTransportModel \
  -IOpenFOAM/lnInclude -IOSspecific/POSIX/lnInclude \
  "$root/applications/solvers/incompressible/simpleFoam/simpleFoam.C" \
  -L"$libs" -Wl,-rpath-link,"$libs" -Wl,--no-as-needed -lfiniteVolume -lfvOptions -lmeshTools -lsampling \
  -lturbulenceModels -lincompressibleTurbulenceModels -lincompressibleTransportModels \
  -latmosphericModels -lOpenFOAM -lPstream -ldl -lm -o "${OSPREY_BUILD_OUTPUT:-$here/ospreySimpleFoam}"
