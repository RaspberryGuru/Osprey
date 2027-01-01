# Osprey M5.27 · coupled SIMPLE and overnight capacity

Benchmark the 450,532-cell powered G025 half-airframe at 15 m/s. Native Blood executes the FP32 SIMPLE loop. WebGPU executes the pressure iterations and selected limited gradients. One local browser tab controls one case. This is a solver benchmark. Running it changes no campaign, fitness weights, candidate archives or Docker settings.

[See the continuous 320-step Linux replay and load comparison](evidence/README.md).

## Run on the Mac

Use a native Terminal, macOS 15+ on arm64, Xcode Command Line Tools, Python 3.9+ and current Chrome with hardware acceleration enabled. In the Osprey checkout on branch `m5242-pillow-talk`, run

```sh
git pull --ff-only
cd M527
sh run.sh
```

The launcher uses Blood 0.0.28 from PATH or fetches the SHA-256-pinned macOS build into a temporary directory. It uses the installed NumPy or installs a wheel into a temporary Python environment. It builds a local shared library and opens a random loopback URL. No Node, Docker, OpenFOAM installation, API keys or cloud compute are needed. Linux developers must provide the matching compiler and Clang on PATH.

1. Connect power and pause other compute work. Keep the page visible. Confirm the GPU line identifies an Apple adapter after starting.
2. Select **Estimate generation**. This times two 4-step segments with each backend. First, run 1–4 from uniform inflow. Then restore a native step-240 checkpoint for 241–244. Each backend retains its original mesh hierarchy, refreshes coefficients from the restored fields and reconstructs gradients. These are disconnected samples. The short check cannot validate a 320-step trajectory.
3. Set the workload. Select **Gen 4 · M5.19** for a larger historical mix. Adjust the aircraft count, extra solves, overhead and margin. **Save JSON** exports raw samples, timestamps, hardware, gates, PCG histories, byte counts and the current projection.
4. For a numerical decision, select **Validate 320 steps**. This samples the native baseline again and runs the hybrid case continuously from uniform inflow. Its hybrid run never reads the late checkpoint. Use **Last 80** to inspect the late force curves. Save this report separately.
5. Leave **Adaptive gradients** on for the main test. Uncheck to force both gradients through WebGPU on all steps for an extra comparison. Use Ctrl+C in Terminal after saving. If the browser is closed during a run, restart the launcher to clear the session.

No performance claim follows from software WebGPU, a throttled tab, failed gates or a user agent that does not identify the adapter. The UI shows timing diagnostics even on HOLD. Compare the complete single-condition estimates before choosing a backend.

## What changed

| Milestone | Implementation |
|---|---|
| 5.27.1 | The native Blood loop requests a WebGPU pressure solve every SIMPLE iteration. Native flux correction, under-relaxation and boundary updates consume the returned pressure. |
| 5.27.2 | Aggregate IDs and topology persist within one case. Blood rebuilds face weights, outlet grounds, inverse diagonals and the smallest-grid factor at every step. One copy of each upper-triangle weight crosses the boundary. A shader refreshes both gather directions. |
| 5.27.3 | The limited Gauss shader handles scalar pressure and all three velocity components with actual ghost samples. Its mesh and buffers stay allocated. The host still needs full gradient readbacks for momentum and SST. |
| 5.27.4 | PT01 checks revisions, payloads and dimensions. The pressure lane batches 1, 2 or 4 cycles based on distance to tolerance. A stalled true residual triggers a native residual check and restart, up to 48 cycles. Gradient routing compares the last two paired whole-call timings for each field. It probes on the first two steps, on a sample restart and every 40 steps. |
| 5.27.5 | A single native gradient of turbulent kinetic energy runs after the pressure request has been sent, while the browser handles pressure. The Python producer and HTTP handler run independently. Omega waits for wall production. The pressure timer already covers this overlap. No overlap discount is added. |
| 5.27.6 | The full check uses the archived OpenFOAM v1912 FP64 trace at every step and checks mean loads over 241–320. The set point is fixed at 0.891209° incidence, +1.274566° elevator and 4.392530 N per front disk. This is a numerical replay at a prescribed operating point, without a new trim search. |
| 5.27.7 | The local viewer plots lift, drag and pitch, breaks down wall time by stage, and extrapolates candidate throughput. |

The CPU uses the M5.23 Blood equations, including the meshWave wall treatment. Python provides orchestration, typed arrays and diagnostics. The compiled Blood Wasm bridge launches WGSL kernels. The host-to-browser link uses little-endian binary arrays over authenticated localhost requests. WebGPU and the host do not obtain zero-copy shared memory through this path. A typical pressure call alone moves about 26.4 MB through loopback. Device timings include JS, queue submission, waiting and mapping. They are not GPU timestamps. The native recomputation of the residual is authoritative. Browser validation errors and nonfinite arrays abort. No wake or solution crosses airframes.

## Numerical decisions

- Blood recomputes the L1 residual on the actual FP32 pressure and compares it to the larger of 1e-7 and 0.01 times the normalized initial residual. The same normalization applies on both backends. The older M5.26 benchmark used a separate L2 criterion from zero with fixed coefficients. Its pressure speedup cannot be applied to a whole solve.
- The short sample checks every pressure decision, relative L2 gradient error ≤ 1e-4 on paired probes, the first-step startup envelope and mean lift, drag and pitch over the restarted four steps. SAMPLE_OK is a wiring and timing result.
- SCREEN_PASS requires a continuous ordered hybrid trace of 320 steps, all pressure checks, gradient audits and absolute mean differences at most 0.10 N lift, 0.05 N drag, 0.004 N·m pitch and 0.0005 Cm over the last 80. The moment normalization is 12.442437 N·m. The report also records drift, block spread and continuity. The operating point can be off trim even with good agreement. One mesh and one operating point cannot validate ranking, stability or physical accuracy.

## Timing model

The quick model bills setup and step 1 once. For the remaining 319 it interpolates time between steps 2–4 and 241–244. The archived native pressure cycle averages give a 17.34% early weight. This is a proxy for iteration difficulty. The low and high scenarios use the minimum and maximum costs in each segment. They are sensitivity bounds on the observed sample, with no statistical confidence guarantee. Auxiliary reference gradients are excluded from the extrapolated recurring cost. The full hybrid condition uses setup plus all 320 measured step wall times, including audits. Shader compilation, downloading, UI refresh, sample restart and loading the reference archive are session work outside the estimate.

The campaign starts with 8,192 proposals and targets 32 ranked airframes. Each can receive one to four centre solves. Balanced cases receive two angle probes and, where feasible, two elevator probes. A cruise record duplicates the final centre. G025 startup is separate. Solver times scale linearly with mean cells as an approximation. The estimate runs a single lane with no assumed parallel speedup.

| Workload | Centres | Probe solves | Aircraft with centres | Mean cells | Equivalent conditions for 32 aircraft |
|---|---:|---:|---:|---:|---:|
| G025 scenario | 64 | 128 | 32 | 450,532 | 192 |
| M5.18 generation 5 | 27 | 48 | 12 | 499,595 | 200 |
| M5.19 generation 4 | 64 | 52 | 18 | 589,337 | 206.2 |

The historical presets use saved condition counts and mean grid sizes. Rejected CAD, retries, lofting, meshing, images, particles, ranking, storage, startup controls and thermal throttling require separate allowances. Changing the probe rate models the resulting workload only. This benchmark does not suppress failed checks or alter eligibility.

## Developer checks

Run `python3 -m unittest -v test_bench` for the fixtures, packet layout and gate tests. With Playwright and Linux Chromium, start the server with `PT_NO_OPEN=1 sh run.sh`, then run `python3 qa.py LOCAL_URL output.json`. Add `--force` for fixed GPU gradients or `--full` for the continuous case. QA explicitly uses SwiftShader and cannot estimate Mac performance. Rebuild the bundled Blood dispatch module with `sh build.sh` if its source changes.

The compressed mesh, six-array native step-240 timing checkpoint and per-step OpenFOAM and Blood controls are fixed test data. See `data/checksums`. G025 uses the same mesh, disk field, reference centre and boundary conditions as the M5.23 wave run. The server only unpacks the pinned case in a temporary directory.
