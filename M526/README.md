# Osprey M5.26 · Pressure convergence

This is a standalone pressure solver benchmark for the G025 aircraft. It runs an FP32 multigrid-preconditioned conjugate-gradient solve from zero to a verified relative residual. The native control uses Blood 0.0.28. The browser runs WGSL through WebGPU, with Blood WebAssembly issuing dispatches through the PT01 adapter.

## Run on an M1 Pro

From the repository root on `m5242-pillow-talk` run

```sh
cd M526
sh run.sh
```

Use macOS 15 or later on Apple Silicon, Xcode Command Line Tools, Python 3 and current Chrome with hardware acceleration. No npm, Python packages, Docker or Colab are needed. If Blood 0.0.28 is missing, the launcher fetches the official macOS arm64 archive (144 MB), checks the pinned SHA-256 and uses a temporary compiler directory. The checked-in WebAssembly module is ready to use.

1. Leave Terminal open while it builds the native library and collects one warmup and five measured CPU solves per case.
2. Chrome opens on a random loopback port. If necessary use the URL printed in Terminal. Keep the tab visible, plug in the Mac and pause competing workloads.
3. Choose **Full benchmark**. Watch the per-case residual chart. The table shows paired values in powered, motor-off order. **Quick check** runs each workload once and leaves the hardware decision open.
4. Select **Save JSON** even if the run reports HOLD. The report contains timing samples, residual histories, field comparisons and hardware labels. The local server does not upload results.
5. Press Ctrl+C in Terminal when done. Use a fresh launcher invocation for an independent CPU baseline. Use `sh run.sh web` for WebGPU-only diagnostics. That mode cannot certify speed against native Blood.

## How to read the result

- **Numerical PASS** requires every solve to finish within 128 cycles. Each field must independently satisfy ‖b − Ax‖₂ / ‖b‖₂ ≤ 0.0001, with a relative field difference below 0.001 versus native Blood when available and below 0.01 versus the corresponding FP64 OpenFOAM field. The JavaScript audit uses double precision and an independent face traversal. Neither that audit nor the OpenFOAM reference drives the iteration.
- **2× target** compares the median single-thread native time with the median single-case GPU time. Both cases must independently reach 2×. Full mode runs one warmup per case followed by five repetitions each of powered, motor off and a simultaneous pair in rotating order. This gives 17 timed rows including warmups and 22 solves. The speed verdict excludes warmups. Software adapters, unidentified hardware, hidden tabs, missing native controls or Quick mode leave the target untested. Check for an Apple adapter on your Mac.
- **Pair throughput** divides summed single-case medians by the median paired wall time. Both lanes run on the same device queue. They share read-only coefficients and have independent RHS, pressure, direction, scalar, residual, and V-cycle state. Equal matrices were verified during export. Different geometries require separate hierarchies.
- Each GPU trial includes a fresh RHS transfer, initialization, all PT01 round trips, device work and full solution readback. A precomputed RHS norm travels with each fixed input. The CPU begins with the same RHS in host memory and ends with its solution there. Both reuse the prepared hierarchy. The browser records preparation and buffer allocation separately. Setup, compiling, preparing the right-hand sides, offline audits and drawing the completed rows are excluded from the speed ratio. This measures a pressure solve after setup. A complete CFD campaign would also have mesh construction, coefficient refresh and outer iterations.
- The numerical and speed verdicts cover this benchmark only. A first SIMPLE step is a startup transient. Do not interpret its forces as cruise loads, or use the pressure speedup to predict a whole-airframe speedup.

## Implementation

| Stage | Implementation |
|---|---|
| M5.26.1 | `solver.js` expands the symmetric upper graph into a row gather, uploads immutable arrays and creates private lane buffers. |
| M5.26.2 | `protocol.js` checks PT01 frames, revisions and bounds. A lane can reuse unchanged RHS values, refresh all entries or issue indexed bit-exact edits. |
| M5.26.3 | PCG search directions, products, reductions and state updates stay on the device. The host never supplies an iteration coefficient. |
| M5.26.4 | A symmetric algebraic multigrid V-cycle runs through 14 grids from 450,532 to 36 unknowns. The hierarchy is constructed offline by strong-edge matching and Galerkin coarsening. |
| M5.26.5 | Blocks of four, two or one steps return one scalar representing the squared true residual. The browser stops at the target, caps at 128 and rejects breakdown or missing results. |
| M5.26.6 | `native/`, `cpu.py` and `audit/` implement the optimized CPU control, independent field checks and offline OpenFOAM replay. |
| M5.26.7 | `run.sh`, `serve.py`, `index.html` and `bench.js` provide the Apple Silicon launch path, live plots, paired tests and export. |

The GPU preconditioner uses one pre- and one post-sweep of weighted Jacobi (weight 0.75). Restriction gathers the residual over each aggregate. Prolongation recomputes the pre-smoothing term and applies the transpose-compatible correction. The coarsest solve applies a precomputed symmetrized inverse from Blood's direct solve. The native control uses M5.23's forward/backward triangular sweeps and factored coarse solve with the same groups. Native checks the recursive residual each step and recomputes the true residual before acceptance. Cycle counts may differ.

The GPU computes the actual residual from x between batches while preserving the recursive PCG residual for the next step. Above 10× the target the next batch has four cycles, above 2× it has two, otherwise one. Both PCG paths use the same FP32 graph, explicit outlet conductance and difference-form fluxes. The two solve paths are native and WebGPU. The third comparison is a separate FP64 OpenFOAM v1912 GAMG reference on the same first-step geometry and operating point.

PT01 starts a new session for each run. For RHS updates with an exact caller-supplied sorted list, indexed scatter is used up to 10%. For unknown changes, the bit scan selects scatter up to 5%. The transport test verifies full, 1% scanned, 8% supplied, 50% dense and unchanged updates against a device mirror bit for bit. The reported speed test forces a new RHS each time so repeated inputs cannot create a cache advantage. Previous pressure and wake fields are never reused. A production solver must rebuild or refresh the coefficient hierarchy whenever its operator changes.

## Reference provenance

The compressed little-endian arrays in `data/` include both first-step right-hand sides, the multigrid operator, transfer maps, preconditioner data and the two unrelaxed reference fields. The server and browser verify the combined checksum. Pressure in the reference files was divided by 0.3 because SIMPLE wrote a relaxed field from a zero start. The first powered OpenFOAM log entry was matched to the archived run. The second case sets disk acceleration to zero. Everything else stays fixed, including geometry, 15 m/s inflow and the original first-step boundary conditions. The two RHS vectors differ by about 4.36% in relative L2.

The archived OpenFOAM setup uses pressure relTol 0.01 and its own normalized residual. The new solver uses relative L2 with a tighter threshold. Raw printed residuals from different definitions are not interchangeable. The benchmark compares the pressure fields directly. See the offline replay evidence for a separate tighter OpenFOAM test.

## Developer checks

- `python3 audit/launcher.py` exercises the missing-compiler branch without downloading. `python3 audit/check.py REPORT.json` independently verifies a result file's counters, thresholds, timings and verdict.
- The test host used Linux Chromium and SwiftShader. With Playwright installed, `python3 qa.py LOCAL_URL RESULT.json --full` runs the browser and verifies the JSON export. The software flags in this script are only for Linux QA. On a Mac use the normal launcher.
- `sh build.sh` rebuilds the dispatch bridge with Blood 0.0.28 and wasm-ld. `sh run.sh` compiles only the native pressure code, using the same prebuilt dispatch module as M5.24.2.
- Fixture regeneration is optional and requires the archived M5.22 G025 job, matching v1912 disk solver and libraries, M5.23 Python sources on PYTHONPATH, NumPy and the M5.23 shared library. From M526 use `python3 audit/foam.py JOB NEW_OUTPUT DISK_EXE` and `python3 prepare.py LIB JOB NEW_OUTPUT` in a disposable checkout. The first command creates isolated one-step replays, the second writes the checked-in fixture layout. With a local server running, `python3 audit/capture.py LOCAL_URL NEW_OUTPUT` saves the two WebGPU solution vectors locally. Include the M526 directory on PYTHONPATH and run `python3 audit/replay.py JOB LIB NEW_OUTPUT` to substitute those vectors into the first Blood SIMPLE step and recompute loads.
