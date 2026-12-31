# Osprey M5.20.1 for Apple Silicon

Apply this patch to the original **M5.20 Docker source folder**. It must contain `Dockerfile`, `engine/mesh517.py` and `release.py`. This branch ships the update only. Keep the archive, run outputs and other local data in the original installation.

## Install from an Osprey checkout

In your GitHub checkout, fetch the branch and export the patch.

```sh
git fetch origin fix/m520-arm64 &&
git show FETCH_HEAD:patches/M5201/Osprey-M520-to-M5201.patch > "$HOME/Downloads/Osprey-M520-to-M5201.patch"
```

In another terminal, open the original M5.20 Docker source directory. Start Docker Desktop and run

```sh
git apply --check "$HOME/Downloads/Osprey-M520-to-M5201.patch" &&
git apply "$HOME/Downloads/Osprey-M520-to-M5201.patch" &&
sh start-mac.sh
```

This also works in a folder extracted from the original M5.20 ZIP. If the check fails, keep your changes and compare the affected files before proceeding. Apply the patch once. Run `sh start-mac.sh` again to start the same container later.

Open [the dashboard](http://127.0.0.1:8081) and select **Start run**. The launcher uses two initial workers, a separate container named `osprey-m5201`, campaign `flight-01-fixed` and new data and scratch volumes. The old container and volumes remain intact.

## What to expect

The Docker build runs the G025 surface check and three deliberate rejection cases. Look for `Surface regression PASS`. The fresh campaign logs `G025 surface PASS` before the volume mesh. OpenFOAM checks connectivity, orientation and closure. CGAL checks the actual triangles read through OpenFOAM for self-intersections. The platform-dependent OpenFOAM intersection count is retained as a diagnostic. The aerodynamic solver and scoring stay unchanged.

The patch was applied and reversed on a clean M5.20 extraction. The patched surface test passed on Linux x86-64. The G025 geometry and checker were also tested under ARM64 emulation. A full campaign on a physical Mac remains unverified.

Patch SHA-256 is `a5ed91ac8253df254acee3fcf2a986a120961bcba5e942719181a2c11cd7bb37`.
