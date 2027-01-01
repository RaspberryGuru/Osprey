# Osprey M5.29.1–3 • Concurrent CFD and synchronization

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
