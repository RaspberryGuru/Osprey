# CPU runtime for the fixed M5.22 benchmark

The launcher uses the existing M5.20.1 image when available. This directory supplies a buildable subset of that engine for a clean checkout. It uses the same version of OpenFOAM, original prescribed-force patch, CGAL surface verifier, CAD modeler, mesher, scoring and capture code. The pre-existing verifier uses C++ with CGAL. M5.22 adds no C++ solver code. The engine builds the upstream solver from its pinned archive. See [foam520](engine/foam520/README.md) for provenance and the GPL.

Only the four benchmark geometries are in scope. All four use the legacy pod builder. The separate fixed dome models, web dashboard, search assets and previous campaigns are omitted. The two JSON propeller files contain the UIUC `apce_12x10` map and matching APC `apc-12x10E` geometry. The [source notes](engine/power/DATA.md) and extraction programs describe the full parent catalogues. Keep the reduced files for this test.

To build explicitly, start Docker Desktop and run these commands from the repository root.

```sh
docker build -t osprey-m522:local M522/runtime
OSPREY_IMAGE=osprey-m522:local sh M522/run.sh quick
```

For the regression suite on the built image, run

```sh
docker run --rm --network none --mount "type=bind,src=$PWD/M522,dst=/benchmark,readonly" \
  --entrypoint python osprey-m522:local -m unittest discover -s /benchmark -v
```

The build needs access to Debian, Python packages and the pinned OpenFOAM source. The benchmark containers run without networking. Blood runs on the host and may need to download the verified Apple Silicon compiler on first use.
