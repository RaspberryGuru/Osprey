# Osprey M5.30 • Compute queue and step timing

This diagnostic investigates the long two-worker submission times and the abrupt change near step 180 on the M1 Pro. It reuses the M5.28 and M5.29.7 numerical drivers. The original benchmark and comparison commands remain available below.

From the root of the Osprey checkout on `m5242-pillow-talk` run

```sh
git pull --ff-only
cd M529
sh run.sh profile full --sensors
open Osprey-M530-profile-full.html
```

Share **Osprey-M530-profile-full.json**. The HTML is an offline summary. Pin the power source, Low Power Mode setting and other workloads for the duration. No privileged access is needed. This is a standalone replay of the G025 benchmark with live solver decisions. It leaves campaign state alone.

| Mode | Queue profile on M5.28 | Repeated window on M5.29.7 |
|---|---|---|
| `profile smoke` | 1 step per case | 241–242, two trials |
| `profile quick` | 4 steps per case | 241–244, four trials |
| `profile full` | 4 steps per case, forward and reverse order | 161–200, four trials plus two host controls if GPU timing is available |

**Queue profile.** Run identical restart inputs with one and two workers under the original driver. Record each explicit compute submission's elapsed time and calling thread CPU time, nearby reads on the other thread, stage name, work count and timestamp duration when supported. The reported time per step is the sum across submissions divided by worker-steps. Combined throughput uses overlapping wall time. A submission that takes a long time while consuming little thread CPU is consistent with blocking or descheduling. Time overlapping a peer's read is descriptive. It cannot identify a particular driver lock. A blocking read includes any hidden copy commands that WebGPU submits internally.

**Repeated window.** Full mode advances M5.28 from uniform inflow, captures the live state after step 160 and builds a reference through 200. Each new trial restores those fields and reruns M5.29.7. The trials alternate progress writing off, on, on, off. The write after step 180 serializes a representative JSON file to temporary storage and atomically replaces it. The payload and filesystem are controlled approximations of the previous benchmark. Serialization and file replacement are timed separately from the solver. Full mode adds on and off controls without GPU timestamps when the timestamp feature is available. Compare the same step numbers across repeats as well as the within-trial change. The reports themselves are saved between trials.

**Device time.** Use native WebGPU timestamp pairs at compute pass boundaries when supported, with the queue tick period obtained from the pinned wgpu-native library. Query buffers are resolved once after each trial, outside its wall timer. Host times include useful GPU work and can overlap GPU intervals. Timestamping itself can perturb scheduling. Invalid GPU timings are flagged and omitted. Use `--host-only` to disable queries or recover from a timestamp feature failure. Use `--single` to omit the second worker. The memory guard can skip the paired case.

**System counters.** Optional `--sensors` samples the numeric counters exposed by macOS through ioreg and pmset roughly once a second. Only selected utilization, temperature, power, clock and speed limit readings are recorded with host timestamps. No raw dumps are saved. Availability varies by hardware and macOS. Absent counters cannot disprove throttling. Sampling adds background activity, so omit this flag for a control run.

**Checks.** The preflight uses the M5.28 OpenFOAM and Blood sample checks. Each measured worker step must match the corresponding control on loads, continuity, convergence decisions and guard usage. `PROFILE_OK` means the requested trials passed, including any indicated host-only fallback. `PARTIAL` indicates a skipped width or invalid timestamp sample. `HOLD` preserves the last available JSON diagnostics. The benchmark makes no changes to the CFD algorithms. Linux functional tests use `sh run.sh profile smoke --software`. Software Vulkan timing cannot establish Metal performance.

---

# Osprey M5.29.4–7 • Live solver comparison on Apple Silicon

This benchmark compares the original M5.28.1 driver with M5.29.7 on the same prewarmed WebGPU device. It keeps the equations, mesh, solver limits and force reductions from M528. Every convergence decision uses current field data. There is no recorded decision replay in this comparison.

## Run from the Osprey checkout

Use native Terminal on macOS 15+ with Apple Silicon and the Xcode Command Line Tools. Keep M527, M528 and M529 together. With the Mac plugged in, pause Docker and other heavy jobs for consistent timings.

```sh
git switch m5242-pillow-talk
git pull --ff-only
cd M529
sh run.sh compare quick
open Osprey-M529-compare-quick.html
```

Check for an Apple device on Metal, then `SAMPLE_OK` for both drivers. For a continuous run use

```sh
sh run.sh compare full
open Osprey-M529-compare-full.html
```

Share **Osprey-M529-compare-full.json** to analyze speed, accuracy and the one-versus-two-worker profile. For any `HOLD`, share the corresponding JSON and terminal error. The original `sh run.sh quick` and `sh run.sh full` still run M5.29.1–3.

| Mode | Solver comparison | Separate queue profile |
|---|---|---|
| compare quick | 8 live steps on each driver. Steps 1–4 from initial fields, 241–244 from the archived step-240 restart. | 48 original-driver steps across 1 and 2 workers |
| compare full | 320 consecutive steps per driver from initial fields. No restart within either trajectory. | 8 restart control steps followed by the same 48-step profile |

The benchmark writes an atomic JSON progress file after each short step, every 20 full steps, at independent audits and after each profile width. These files are for inspection. They do not hold restart fields. A new invocation replaces its own progress file. Use `--out second.json` to retain earlier results. Only completed runs write a new HTML report.

- Both main comparisons run **one solve at a time**. The optional second worker is used only to diagnose the previous queue slowdown. Add `--single` to limit profiling to one worker. The memory guard may skip the two-worker profile, returning `PARTIAL`. Check the two solver results in the JSON separately.
- `SAMPLE_OK` covers the short windows. `SCREEN_PASS` requires full live agreement and archived OpenFOAM checks. A failed check produces `HOLD` with a position and diagnostic, never a fallback to a different solver.
- M5.28 runs first. The speed ratio is baseline solver seconds divided by candidate solver seconds. Values above 1 favor M5.29.7. Both sums exclude setup, independent audits, diagnostics, queue profiling and output. Compare runs on the same device. Repeat if the difference is small or thermal throttling is likely. These measurements cover one G025 condition at 15 m/s. They exclude geometry generation, remeshing and campaign overhead.

## What changed

**5.29.4 • Command timing.** One and two workers use the original driver with a shared queue. Each worker records time in encoder creation and pass opening, command recording and pass closure, finalization, submission, blocking reads, and waiting for the encoder lock. The JSON includes cumulative and peak call duration per worker batch. These are host wall times. GPU work, driver backpressure and host scheduling can contribute to them. Avoid summing overlapping times across workers.

**5.29.5 • Independent reads.** The two coarse coefficient arrays, pressure normalization and first decision are copied into one reusable staging allocation and mapped together. Pressure force, shear force and continuity are mapped as a second group at the end of each step. The shader decisions add small diagnostics. Fewer waits can come with slightly more bytes or dispatches. The report shows all three counts. Compute submissions count compute passes only. Extra copy submissions appear under `pack_submit`.

**5.29.6 • GPU convergence decisions.** The GPU updates per-component transport masks after every residual in a prefix of three velocity sweeps and two sweeps for each scalar. Converged components stop receiving writes, including components already converged on entry. The host validates the mask history, applies the existing representable-correction check after sweep three if required and continues unresolved components up to the original eight-sweep cap. The pressure shader decides whether to stop, restart or schedule another 1, 2 or 4 PCG cycles. The CPU checks each decision against the original rule, enforces 48 cycles, issues the selected block and still performs the coarse Blood factorization. There is one pressure decision read per completed block. A disagreement at an FP32 threshold is a reason to stop and investigate.

**5.29.7 • Live validation.** Both drivers independently restore the same inputs. Every candidate step checks the ten measured force, moment and continuity outputs against its matching M5.28 step. It also checks sweep counts, guarded components, PCG cycles and restarts. Absolute cross-driver limits are 0.001 N, 0.0002 N m and 1e−6 for normalized continuity. The independent Blood checks cover pressure residual, gradients, force reduction and projected pressure moment at steps 1, 4, 80, 160, 240 and 320 in full mode, or the endpoints of each short window. See the [archived OpenFOAM FP64 reference](../M527/g025_wave.csv). The inherited full check compares the final 80-step means within 0.10 N lift, 0.05 N drag, 0.004 N m pitch and 0.0005 Cm. Startup discrepancies are reported separately. Numerical agreement on this mesh checks solver consistency. Physical airframe validation requires separate evidence.

For the optional one-row GPU regressions run `OSPREY_GPU_TEST=1 python3 -m unittest -v` with the dependencies installed. Linux software Vulkan is available through `sh run.sh compare quick --software` for functional tests only.

---

## Earlier benchmark · M5.29.1–3 • Concurrent CFD and synchronization

Use this benchmark to decide how many independent solves to keep in flight on one device, and whether changing when the CPU waits for GPU results is worth investigating. It reuses M5.28.1's FP32 solver, G025 fixture and stopping rules. There is no campaign, solver optimization or change to checkpoints.

## Apple Silicon

From the root of the Osprey checkout on `m5242-pillow-talk` run

```sh
git pull --ff-only
cd M529
sh run.sh quick
open Osprey-M529-quick.html
```

Keep the Mac plugged in with Low Power Mode off. Stop other heavy jobs for a clean comparison. The launcher uses native WebGPU on Metal, macOS 15 or later, Xcode Command Line Tools, Blood 0.0.28 and Python 3.11–3.14. Keep the sibling M527 and M528 directories. The same temporary toolchain setup as M528 downloads missing dependencies including psutil for memory samples. No Docker or browser service is needed.

| Command | Steps per start per case | Rounds | Replay pairs per scope per start | Timed live steps at all widths |
|---|---:|---:|---:|---:|
| `sh run.sh smoke` | 1 | 1 | 1 | 30 |
| `sh run.sh quick` | 4 | 2 | 4 | 240 |
| `sh run.sh full` | 4 | 4 | 8 | 480 |

Start with quick. Use full to check consistency, especially if two widths are close. Full repeats the short windows. Running a 320-step trajectory is a separate M528 test. Add `--max-width 4` to cap the number of simultaneous cases, or `--out second.json` to preserve an earlier run. Each run replaces its own output files. JSON is atomically updated after the serial audit, each synchronization trace and every completed width. The HTML summary is written on completion. Share the **JSON** for analysis.

## M5.29.1 • Independent states on one mesh

One worker thread per case uses a single device and queue. The cases share fixed topology, geometry, source and reference data, coloring, multigrid maps and compiled pipelines. Each has private flow, coefficients, residuals, solver scratch and coarse factor. The benchmark verifies buffer identities and refuses writes to shared inputs. Every worker runs from both an initial state and an archived step-240 restart, alternating across workers and then swapping. The reference is the same aircraft at the same operating point. Different meshes or changed propeller sources would require additional memory.

The serial control checks steps 1–4 and 241–244 using the M527 sample audit. It gates the first step and the late four-step mean against archived FP64 OpenFOAM loads, checks convergence and verifies gradients and pressure on the first and last step of each window with Blood. Intermediate startup excursions are reported in `audit.sampled_max_abs`. Every timed step must match the corresponding serial control's sweep and pressure cycle counts and converge with finite loads. Absolute tolerances are 0.001 N for forces, 0.0002 N·m for moments and 1e-6 for normalized continuity. These are short-window checks only.

## M5.29.2 • Throughput, latency and memory

Widths go 1 → 2 → 4 → 8 and then reverse on alternate rounds. Threads start at a barrier. The command encoder is locked only during encoding and submission of each compute batch. Other workers can submit while one waits for results. The measurement includes live decisions, convergence checks, host scheduling and blocking reads. It excludes setup, state restoration, reference audits, validation and output. This measures concurrent host workloads on one queue. GPU kernel overlap is hardware and driver dependent.

- **Steps/s** is total completed SIMPLE steps divided by elapsed batch wall time, from the earliest worker start to the last finish, summed over the two starts. The summary uses the median round rate. Compare speedup with width one and check the range for drift. Favor the smallest width with repeatable throughput near the best.
- **Per-case latency** in the HTML is the median worker elapsed time divided by its step count. JSON `per_step_ms` is the reciprocal aggregate rate in milliseconds. It can fall while the time to finish a single case rises.
- Each batch records worker start/end offsets, encoder time, encoder lock waits, readback times, host writes, bytes, dispatches and compute submissions. Overlapping worker durations cannot be added to estimate wall time. `common_host_span_s` is the overlap of all host intervals.
- Logical buffer sizes are exact for the active storage buffers. RSS and available system RAM are sampled every 200 ms and at width boundaries. Wider allocations stay resident during descending rounds. RSS can include GPU allocations on unified memory, so avoid adding those columns together. Driver, staging and application allocations can exceed logical sizes.
- Before expanding, the guard budgets 2 GiB available after adding private buffers and 128 MiB per additional worker. Low headroom skips larger widths (`PARTIAL`). A sampled minimum under 1 GiB stops the run after that width (`HOLD`). Sampling cannot prevent every out-of-memory event.

## M5.29.3 • What synchronization costs

Each of steps 1 and 241 has three measurements.

1. **Live** counts blocking reads by purpose, time and bytes. This includes waiting for useful GPU work, copying data and API overhead. The same calls are measured during every concurrency trial.
2. **Idle** repeats each distinct read size 24 times after a queue drain. This estimates the blocking API cost on an idle queue. Subtracting it from live wait times would still mix useful GPU work with scheduling effects.
3. **Matched replay** records dispatches, CPU writes and expected read values from a live step. Both variants use the same preallocated staging buffers and async mapping calls, and copy every result at its original point. One waits immediately. The other waits at the end. Order alternates between pairs. The pressure-only replay reconstructs the momentum prefix outside its timer. Every read must be finite and exactly equal to its captured value or the test stops.

A positive signed difference means deferring the waits reduced elapsed time on that recorded path. Look for a repeatable sign, useful magnitude and narrow spread in both windows. The pressure scope is nested within the whole step. The live solver needs data-dependent decisions and a coarse factorization. Replays freeze these decisions and omit their CPU calculations in **both** variants. They isolate the timing effect of when the host waits under those conditions. They cannot promise that gain in a live solver or measure GPU execution time directly.

`SAMPLE_OK` means the selected trials passed. `INCOMPLETE` is a progress snapshot. For `HOLD`, inspect the JSON error and terminal traceback. If the run fails, use the current JSON since an HTML file from an earlier run can still exist.

## Developer checks

Run `python3 -m unittest -v` with NumPy, psutil and wgpu 0.31.1 installed. Linux requires a local Blood 0.0.28 toolchain and Clang 19. For software Vulkan use `sh run.sh smoke --software`. Software-adapter timings only exercise the instrumentation.

## M5.29.7 local verification

Linux x86-64, Blood 0.0.28, wgpu 0.31.1, Mesa llvmpipe, G025 powered half mesh. The live candidate ran 320 steps from uniform inflow. Lift, drag, pitch and normalized continuity reproduced the [M528 Linux trace](../M528/evidence/resident.csv) exactly at all 320 steps. Pressure cycle counts also matched. No pressure checks failed. The six independent Blood probes measured a peak gradient relative L2 difference of 1.71e−7.

| Final 80-step mean | M5.29.7 | OpenFOAM FP64 | Signed difference |
|---|---:|---:|---:|
| Lift, N | 39.95399553 | 39.95314545 | +0.00085008 |
| Drag, N | 8.73811278 | 8.73826702 | −0.00015424 |
| Pitch, N m | 0.11505740 | 0.11510619 | −0.00004880 |
| Cm | 0.00924718 | 0.00925110 | −0.00000392 |

Peak absolute differences against OpenFOAM during the trajectory reached 1.696 N lift, 0.784 N drag and 0.194 N m pitch. The final-window check allows startup differences.

In a separate live quick comparison all eight steps matched the original driver on all ten outputs. Blocking reads fell from 162 to 66. Read payload rose from 9,128 to 11,216 bytes and compute dispatches rose from 4,138 to 4,252. The original driver completed 48 additional profile steps with identical outputs across one and two workers. Software-adapter timings cannot establish Metal performance.
