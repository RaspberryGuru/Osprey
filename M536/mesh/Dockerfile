FROM python:3.11-slim-bookworm AS build
RUN apt-get update && apt-get install -y --no-install-recommends g++ libcgal-dev
COPY verify520.cpp /src/
RUN g++ -std=c++17 -O1 -fno-fast-math -ffp-contract=off -frounding-math /src/verify520.cpp -lmpfr -lgmp -o /ospreySurfaceCheck
FROM python:3.11-slim-bookworm
ENV WM_PROJECT_DIR=/usr/share/openfoam FOAM_ETC=/usr/share/openfoam/etc WM_PROJECT_VERSION=v1912 HOME=/tmp PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
RUN apt-get update && apt-get install -y --no-install-recommends binutils nodejs openfoam=1912.200626-1+b1 libmpfr6 libgmp10 libgomp1 && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir --only-binary=:all: numpy==2.2.6 scipy==1.15.3 manifold3d==4.0.0
# Resolve the host UID for OpenFOAM even on Macs whose UID is 501.
ARG RUN_UID=10001
RUN getent passwd "$RUN_UID" >/dev/null || echo "osprey:x:$RUN_UID:100:Osprey:/tmp:/bin/false" >> /etc/passwd
ENV USER=osprey
RUN test -r "$FOAM_ETC/caseDicts/mesh/generation/meshQualityDict.cfg" && command -v addr2line && command -v snappyHexMesh && command -v refineHexMesh
COPY --from=build /ospreySurfaceCheck /usr/local/bin/
COPY . /mesh/
WORKDIR /mesh
RUN chmod -R a+rX /mesh && python -c 'import generate' && node -e 'require("./engine").aircraft(require("./g025.json").p)'
ENTRYPOINT ["python","-u","/mesh/generate.py"]
