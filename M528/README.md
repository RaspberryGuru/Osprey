# Osprey M5.28 · Native WebGPU benchmark

Measure one powered G025 condition at 15 m/s on your Mac. The benchmark compares serial Blood, Blood with parallel transport sweeps, and a resident WebGPU solver. All three start from the same 450,532-cell OpenFOAM half mesh. The reference is the archived OpenFOAM v1912 FP64 trace. The solver uses FP32. Only validation and host reporting use wider reductions.

## Run on an M1 Pro

Use a native Terminal with Xcode Command Line Tools on macOS 15+ and Apple Silicon. Connect power and pause Docker and other heavy compute. From the Osprey repository root on `m5242-pillow-talk` run

```sh
git pull --ff-only
cd M528
sh run.sh quick
```

Each completed run writes a self-contained HTML summary next to the JSON. Open the HTML locally to inspect the signed load differences, case times and geometry checks. The first adapter line should name an Apple device and Metal. No browser, local server, OpenFOAM installation or GPU runtime selection is needed. The launcher does not read or change ongoing campaigns.

* **Quick** samples 1–4 and 241–244. The latter four use an explicit step-240 restart. Look for `SAMPLE_OK` and send `M528/Osprey-M528-quick.json`. This is a timing estimate and a short numerical check.
* **Full** runs the eight CPU samples again and all 320 WebGPU steps continuously from uniform inflow. Run `sh run.sh full` from M528. Send `Osprey-M528-full.json`. Only this test can return `SCREEN_PASS`.
* **HOLD** means inspect the JSON and terminal error before using any performance numbers. The driver saves partial results at audit points and every 20 steps. These are inspection files, not solver restarts. Repeating a mode replaces its JSON. Use `--out my-test.json` for a separate file.

For a CPU scaling check, compare `sh run.sh quick --workers 1 --out one.json` with the default four workers. The option sets host workers, not simultaneous CFD jobs. Use `--aircraft 32 --conditions 6` to change the serial work projection. These arguments do not launch extra cases.

Keep M527 and M528 side by side. M527 supplies the tested Blood kernels, case reader, checksum-verified fixture, trace, audit gates and multigrid shaders. Blood 0.0.28 on PATH is preferred. Otherwise the Mac launcher downloads a temporary pinned arm64 compiler and verifies its SHA-256. It uses Python 3.11–3.14 with NumPy and wgpu 0.31.1, installing missing wheels in a temporary environment. If only an older Python is available, the Mac launcher fetches checksum-pinned uv 0.8.22 and uses it to provision a temporary Python 3.12. Downloads require internet access. No global packages are installed by the launcher.

## What runs where

| Part | Implementation |
|---|---|
| 5.28.1 | Native wgpu-py and wgpu-native. Metal on macOS, Vulkan on Linux. No browser message bridge. |
| 5.28.2 | Keep face, cell, flux, velocity, pressure, gradients, turbulence and multigrid buffers in one device context. Reuse pipelines and bind groups. |
| 5.28.3 | Probe a sparse implicit geometry cache on four edits. Compare each child on the device bit for bit against a fresh build. |
| 5.28.4 | Pack face geometry, boundary ghost weights, cell volumes, source terms and directed incidence once. Check pressure moments with independent precomputed per-face weights. |
| 5.28.5 | A bounded host pool prepares topology, mesh metrics, graph colours, wall weights and hierarchy maps. Blood workers process disjoint output slices with a barrier between colours. |
| 5.28.6 | Multicolour symmetric Gauss–Seidel for U, omega and k on the device and in a separate CPU control. Validate every interior adjacency. Preserve fixed omega cells. Stop each component independently at 10% of its initial residual. |
| 5.28.7 | Assemble momentum, pressure and SST coefficients, solve, correct flux and velocity, limit gradients and integrate pressure and shear on the device. Refresh every level's weights at each SIMPLE step. |
| 5.28.8 | Sample and continuous checks against OpenFOAM, independent Blood residual and gradient audits, transfer counts, timing by stage and generation projections. |

### Data movement and accuracy

The first pressure solve reads coefficients to select the multigrid hierarchy. Subsequent solves reuse only the connectivity. The coarsest matrix (at most 48 cells) goes to Blood for factorization and the small factor comes back. Pressure PCG batches 1, 2 or 4 cycles between true residual checks, with a 48-cycle cap and restart on stagnation. Pressure tolerance is max(1e-7, 0.01 × initial). Device errors and missed gates are reported. Momentum and SST recompute flow-dependent terms everywhere even after a local geometry change.

The device sums each wall face about the actual CG, including viscous traction. The independent check uses Blood on the same fields and checks pressure again using the per-face coefficient 2ρ[(z−zCG)Sx − (x−xCG)Sz] with the two accounting for symmetry. Group averaging is unnecessary. Pressure, velocity and turbulence fields are never reused between aircraft.

The JSON separates ordinary API traffic, initial uploads and audit readbacks. Byte counts cover explicit buffer reads and writes in the application. They exclude internal command traffic, memory reads in shaders and driver copies. On Apple Silicon these counts cannot be equated to external DRAM bandwidth. The full run checks pressure on every step and uses separate Blood probes at 1, 4, 80, 160, 240 and 320. Additional wall-load checks run at those same steps. Quick probes are 1, 4, 241 and 244. These checks deliberately read large fields. A report includes both the audit time and the elapsed session time.

Full acceptance uses the M527 last-80 mean limits of 0.10 N lift, 0.05 N drag, 0.004 N·m pitch and 0.0005 Cm. The relative L2 gradient limit is 1e-4. The quick gate checks initial loads and the four restarted means. Multicolour sweeps change rounding and update order. Inspect the maximum transient differences, late drift, spread and continuity as well as the pass label. Agreement at one prescribed condition cannot establish trim, wake accuracy, stability, rank ordering or airframe safety.

### Geometry scope

The 8 mm geometry experiment uses the M5.25 implicit G025 representation in `G025.json`. It omits internals and uses the original probe's simplified external parts. Each resident block has 8 × 8 × 8 samples. Compare primitive data and loft rings, then invalidate the union of the old and new expanded bounds. Untouched active tiles reference the immutable parent. The bitwise comparison is over active child tiles. Outside them the field is implicit. The reported times cover packing and dispatch of the selected blocks through device completion, excluding dependency selection, verification and compilation of the parent from child timings. For broad edits a complete rebuild can win.

The test isolates geometry reuse. It creates neither a new polyMesh nor an aerodynamically validated mutant. All CFD timings are for the existing G025 fixture. A changed mesh requires fresh topology, geometry and flow state.

### Reading the estimate

The resident model includes mesh import, buffer preparation, lazy pipelines, the first pressure setup and solver steps. Separate diagnostics, device discovery, compilation of Blood, downloads, the geometry experiment, CPU controls and output writes are excluded. The quick estimate charges step 1 once, then weights early and late samples by the archived pressure cycle mix, following M527. The min/max sensitivity is not a confidence interval. Full mode sums the continuous steps. The serial generation projection multiplies by aircraft and conditions. It omits candidate generation, meshing, failures, images and ranking. Do not divide it by the CPU worker count.

For 32 × 6 conditions, five minutes requires 1.56 s per condition at serial throughput, before overhead. A lower communication volume alone does not establish this. Compare the three estimates on the same hardware first. The optional M527 comparison on macOS is against the historical 144.49 s quick estimate and depends on machine load.

## Linux checks

With Blood 0.0.28, its Clang toolchain, Python 3.11+ and Vulkan available, run `sh run.sh quick`. To explicitly permit a CPU software Vulkan adapter, add `--software`. A CPU adapter suppresses the device speed projection. With NumPy and wgpu installed, `python3 -m unittest -v test_native` tests the host layouts, cache dependencies and time model without launching a solver.

[Workspace validation and force history](evidence/README.md)

## FP32 transport convergence update

The original SGS monitor can stall after a late restart when the hardware computes a fused multiply-subtract. Even if the next stored FP32 velocity would be identical, the product of the diagonal and that velocity can differ slightly from the right-hand side. Summing the absolute differences over 450,532 rows makes this visible.

The default test is still a tenfold reduction of each component's initial L1 residual. If a component remains active after at least three symmetric sweeps, the solver also tests the representable update. For diagonal d, current value x and assembled row value v (including neighbour terms), the additional metric is

```text
raw     = |v - d x|
move    = |d| |float32(v / d) - x|
guarded = max(move, raw - 3 epsilon32 |v|, 0)
```

The sum of guarded values must meet the same target based on the original raw residual. This also bounds the residual beyond a small local FP32 allowance. The allowance is a numerical policy, not a proof of hardware rounding behaviour. A genuinely stalled row with a significant correction still causes HOLD at eight sweeps. All pressure, gradient and OpenFOAM gates are unchanged.

The JSON records raw per-sweep totals, targets, additional checks and any components accepted by that check. Component indices 0, 1 and 2 correspond to x, y and z for velocity. An arithmetic failure includes the exact step and partial trace under `resident.failed_step` and `resident.failed_sgs`. To keep a previous report, run `sh run.sh quick --out Osprey-M528-retest.json`. Run the live shader regressions with `OSPREY_GPU_TEST=1 python3 -m unittest -v test_native test_sgs` in a Python environment with the dependencies installed. The continuous trace in evidence predates this update.
