# Both stages use the Docker host's native Linux architecture.
# Debian Bookworm supplies the same OpenFOAM release on arm64 and amd64.
FROM python:3.11-slim-bookworm AS foam
ENV WM_PROJECT_DIR=/usr/share/openfoam \
    FOAM_ETC=/usr/share/openfoam/etc \
    WM_PROJECT_VERSION=v1912 \
    OSPREY_SOLVER=/usr/local/bin/ospreySimpleFoam \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 \
    NUMEXPR_NUM_THREADS=1 VTK_SMP_MAX_THREADS=1
RUN apt-get update && apt-get install -y --no-install-recommends \
        ca-certificates openfoam=1912.200626-1+b1 \
    && rm -rf /var/lib/apt/lists/*

# Compile only the custom steady-state solver against the packaged FP64
# libraries. build.py fetches a SHA-256 pinned upstream source archive.
FROM foam AS compiler
RUN apt-get update && apt-get install -y --no-install-recommends g++ tar bzip2 \
    && rm -rf /var/lib/apt/lists/*
COPY engine/foam520/ /build/
RUN FOAM_LIBBIN=/usr/lib OSPREY_BUILD_OUTPUT="$OSPREY_SOLVER" python /build/build.py \
    && chmod 0755 "$OSPREY_SOLVER"

# Use a separate build layer to reuse the existing solver and Python caches.
FROM compiler AS predicates
RUN apt-get update && apt-get install -y --no-install-recommends libcgal-dev \
    && rm -rf /var/lib/apt/lists/*
COPY engine/verify520.cpp /build/
RUN g++ -std=c++17 -O1 -fno-fast-math -ffp-contract=off -frounding-math /build/verify520.cpp \
    -lmpfr -lgmp -o /usr/local/bin/ospreySurfaceCheck

FROM foam AS runtime
RUN apt-get update && apt-get install -y --no-install-recommends \
        nodejs libgomp1 libgl1 libx11-6 libxrender1 libxt6 fonts-dejavu-core passwd \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd -g 10001 osprey \
    && useradd -m -u 10001 -g 10001 -s /usr/sbin/nologin osprey \
    && install -d -o 10001 -g 10001 -m 0755 /data /scratch
WORKDIR /opt/osprey
COPY requirements.txt ./
RUN python -m pip install --no-cache-dir --only-binary=:all: -r requirements.txt \
    && python -m pip check
COPY --from=compiler /usr/local/bin/ospreySimpleFoam /usr/local/bin/ospreySimpleFoam
RUN apt-get update && apt-get install -y --no-install-recommends libmpfr6 libgmp10 \
    && rm -rf /var/lib/apt/lists/*
COPY --from=predicates /usr/local/bin/ospreySurfaceCheck /usr/local/bin/ospreySurfaceCheck
COPY engine ./engine
RUN chmod -R a+rX engine
ENV PYTHONPATH=/opt/osprey/engine HOME=/home/osprey \
    MPLBACKEND=Agg MPLCONFIGDIR=/tmp/osprey-mpl
USER 10001:10001
# Validate the exact CPU executable and native Python wheels as the app user.
RUN node -e 'if (+process.versions.node.split(".")[0] < 18) process.exit(1)' \
    && python engine/foam520/test_slab.py \
    && python engine/test_surface520.py \
    && python engine/test_native520.py \
    && python engine/traces.py --self-test \
    && python -c 'import campaign517, search519, tempfile, pathlib; from PIL import features; from pop517 import baseline, build; assert features.check("webp"); root = tempfile.TemporaryDirectory(); print("G025 CAD mass (g)", build(baseline(), pathlib.Path(root.name)/"model")["g"])'
CMD ["python", "engine/test_native520.py"]
