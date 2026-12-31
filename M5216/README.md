# Osprey M5.21.2–6 · CPU benchmark

This experiment measures the cost of reconstructing gradients and assembling bounded upwind momentum convection on a connected half-aircraft mesh. The numerical kernels run in Blood 0.0.28, in FP64, on the CPU. C11 handles geometry setup, portable thread dispatch, validation and reporting. There is no new C++ or GPU code.

## Run on Apple Silicon

Use the terminal in your existing Osprey checkout on main. With the Docker campaign paused, run

~~~sh
git pull --ff-only && sh M5216/run.sh full
~~~

The benchmark reads its own files and keeps its results beside the launcher. It never reads Docker volumes. To use the shorter test while Docker is active, omit full.

The Git distribution includes the complete mesh in 18 compressed parts. The launcher reconstructs the snapshot in a private temporary directory, verifies its SHA-256 before any toolchain download and removes the temporary copy on exit. No manual assembly, Git LFS, separate ZIP or OpenFOAM installation is required.

From the M5216 subdirectory the commands are

| Command | Use | Maximum CPU workers |
|---|---|---:|
| sh run.sh | Docker still running | 2 |
| sh run.sh full | Otherwise idle M1 Pro | 6 |
| sh run.sh full 4 | Longer test with a lower limit | 4 |

The second argument can be any integer from 1 to 6. The benchmark includes the calling thread in that limit. Quick and full modes use different sample counts. To compare two changes, use the same mode, cap, power settings and background load. macOS schedules the threads. Six workers does not guarantee assignment to the six performance cores.

Use macOS 15 or newer, Apple Silicon and the Xcode Command Line Tools. The script checks the Apple SDK and fixture before the compiler download. It uses Blood 0.0.28 from PATH if present, otherwise it downloads the [official macOS arm64 build](https://github.com/anomalyco/blood/releases/tag/v0.0.28) to a private temporary directory and checks the SHA-256 embedded in run.sh. Allow about 144 MB per such download and 1 GB of temporary disk. No installation, sudo, Python, browser service or Docker access is needed. Closing normally cleans up the temporary compiler and build. Both programs can still contend for CPU and memory bandwidth. Allow about 1 GiB RAM for a two-worker benchmark and 2.5 GiB at six, plus compilation and the rest of your system.

The terminal reports a timestamped Osprey-M5216 JSON path. Open report.html locally and drop your JSON on it. The companion results.html also includes both Linux reference runs. Nothing is uploaded. PASS means the numerical checks passed. Read the timings independently. A failed check stops the benchmark. If a failure occurs, keep the first error and its preceding lines.

## What changes

| Milestone | Code | Test |
|---|---|---|
| M5.21.2 | bench/mesh.c, bench/kernel.c | Read the full G025 mesh and compact its directed faces into contiguous rows. Compare the previous scalar Blood algorithm on this mesh. |
| M5.21.3 | bench/pool.c | Keep a bounded pool of worker threads, balance by directed face count and compare with new threads per sweep. |
| M5.21.4 | blood/gradient.blood and bench/kernel.c | Share face geometry across four SIMD lanes for pressure and velocity. Test the original layout and a spatial ordering using a Morton key. |
| M5.21.5 | blood_upwind in blood/gradient.blood | Build the bounded convection diagonal, off-diagonal entries and boundary source, and evaluate the resulting operator on the velocity. |
| M5.21.6 | bench/schedule.c and bench/main.c | Use measured batch time to choose active workers and simultaneous jobs, then test that decision on fresh replays. |

The working set contains 446,280 real cells, 1,372,465 internal faces and 32,177 boundary faces. Each internal face contributes two directed records, for 2,777,107 in total. This mesh comes from the powered g025x2945 half-span case at 15 m/s and 2° incidence. The snapshot preserves its mixed topology, symmetry plane, body and far field. It has no tiling. The previous M5.21.1 benchmark used duplicated stencils and a different face count.

## How to interpret the measurements

- Compare scalar launch, scalar pool, fused original and fused Morton at the same worker count. Every variant computes the same limited linear Gauss gradient for p, Ux, Uy and Uz. The four-lane version shares geometry in the Gauss pass and again in the limiter pass. Morton sorting changes cell storage while retaining within-cell face order and neighbour identities. Only sort keys are quantized. The FP64 geometry is unchanged.
- The order selector sums the per-width fused medians and adds a share of the repack cost for each width. It uses Morton if the total is at least 3% below original, assuming 320 reuses. The keys are generated offline. The loader and repack timers are reported separately.
- Compare combined against legacy_combined for a matched workload. Both use the same new Blood convection operator. The legacy control uses the scalar Blood gradient in original order plus independent thread launches. Combined uses the selected fused layout and one persistent dispatch. Neither number is a timing of OpenFOAM. The assembly-only row isolates the new operation. There is no baseline for its speed in the existing solver.
- Widths run in ascending order, omitting five for a cap of six. The benchmark verifies the untimed warm-up for each kernel and width before collecting 8 quick or 16 full timings, rotating variant order. Queue samples time entire batches. One job means a gradient plus convection replay on a separate copy of the same snapshot. Copies occupy independent buffers. This measures contention across jobs but does not model the different iteration counts of distinct candidates.
- Ready depths are 1, 2 and the cap when distinct. Training uses 4 quick or 7 full trials per candidate plan. It prefers fewer workers within 4% of the fastest mean, then more simultaneous jobs. Each job holds a disjoint span, with spare lanes redistributed on the last partial batch. There is a single total limit, including during queue drain. Fresh confirmation uses 6 or 9 interleaved trials of each policy. One fixed policy uses one thread per ready job. The other dedicates the full cap to one job at a time.
- A fixed_plan decision means the learned allocation duplicated a control. The measurements then show run-to-run variability. A distinct allocation must lower mean time by at least 5% and win more than half of the rounds against both controls to count as faster_in_replay. Otherwise the decision is inconclusive. These are screening criteria. The program does not change any campaign settings.

## Reference and limits

The reconstructed g025.bin contains every input cell of step 240. To keep the download small it includes 98,304 direct comparison rows, covering all 31,460 boundary-adjacent cells and a deterministic sample of 66,844 interior cells. Each gradient variant also checks all cells against scalar Blood, and each matrix replay is checked on every cell against an independently accumulated face sum. The full Linux checks use all 446,280 comparison rows at both steps 240 and 245. See evidence/ and tools/reference.txt.

OpenFOAM v1912 postProcess supplied grad(p) and grad(U). Its single-field divergence utility was used together with NumPy upstream selection and the bounded correction to produce a separate reference for convection. Internal upwinding uses the signed flux. Both inward and outward prescribed far-field values contribute. Zero-gradient outlet terms cancel in the bounded operator. The largest allowed relative L2 error per field is 1e-9 and the absolute component limit is 1e-5. Errors in different field units are displayed separately as relative errors.

The program holds the mesh and fields fixed. It does not solve the complete momentum equation, rebuild boundary values as the solution changes, solve pressure or turbulence, or advance SIMPLE. Its timings omit integration into a live solver, meshing, trim and ranking. Your running OpenFOAM container stays unchanged. A future integration would need a paired campaign using identical restarts and a comparison of force histories, trim, ranking and aircraft per hour.

## Development and reproduction

A full Git checkout includes data/g025.gz.000 through data/g025.gz.017. The original ZIP included the identical raw g025.bin instead. Linux development requires Blood 0.0.28 on PATH with its Clang/LLD toolchain. The unit and thread tests can be run with

    sh tools/test.sh

To regenerate references on Linux use the original powered solver, case and v1912 environment described in tools/reference.txt. That case and its solver are external to this package. Use an empty output location. With no --samples flag the exporter keeps every reference cell.

    sh tools/reference.sh /absolute/path/to/ten/case /absolute/path/to/poweredSolver /absolute/new-output
    D=/absolute/new-output
    python3 tools/fixture.py "$D/case" 240 "$D/div240.bin" "$D/240.bin"
    python3 tools/fixture.py "$D/second" 245 "$D/div245.bin" "$D/245.bin"
    python3 tools/fixture.py "$D/case" 240 "$D/div240.bin" "$D/g025.bin" --samples 98304
    (cd blood && blood build --release --emit staticlib -o "$D/gradient.a")
    cc -std=c11 -O3 -ffp-contract=off -fno-fast-math bench/main.c bench/mesh.c bench/pool.c bench/check.c bench/kernel.c bench/schedule.c "$D/gradient.a" -lm -pthread -ldl -o "$D/benchmark"
    "$D/benchmark" full 4 "$D/240.bin" "$D/step-240.json"
    "$D/benchmark" full 4 "$D/245.bin" "$D/step-245.json"

Use a fresh, unopened output filename per run. The launcher verifies the distributed snapshot hash. The direct developer commands accept the two trusted exports. The test is intentionally specific to this mesh topology, patch ordering and solver schemes.
