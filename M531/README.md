# Osprey M5.31 · Apple Silicon calibration

Run the full study on the M1 Pro before renting the M4. Use the same checkout on both machines. The study runs outside Docker and leaves campaign state alone.

From the repository root on `m5242-pillow-talk`

```sh
git pull --ff-only
cd M531
sh run.sh --full
open Osprey-M531-full.html
```

Share **Osprey-M531-full.json**. The smaller `.profile.json` contains the workgroup choices and the decision to keep them or stay at 128. The offline HTML lets you compare the measurements. Repeated runs replace identically named reports. To preserve one, use `--out M1-full.json` or copy all three files. Paths are relative to M531.

Requirements include macOS 15+ on arm64 with Metal, Xcode Command Line Tools and the sibling M527–M529 directories. The launcher reuses M529’s temporary bootstrap for Blood 0.0.28, Python 3.11–3.14 and wgpu 0.31.1. SciPy supplies sparse graph traversals. A local installation avoids temporary downloads. A fresh install requires internet. The first compilation and shader warmup can take a while.

Keep the Mac on power and keep power mode, other workloads, OS builds and driver versions as comparable as possible. The suite runs without administrator privileges. Default telemetry samples available ioreg and pmset counters about once per second. Missing frequency data cannot establish thermal throttling. Optional `--power` attempts `sudo -n /usr/bin/powermetrics --samplers gpu_power -i 1000 -n 1` repeatedly on macOS only with existing authorization. It never prompts or changes system settings. It collects only recognized GPU frequency, active residency and power readings. Sampling failure is recorded and does not stop CFD. Use the same sampling settings for both machines. `--no-sensors` disables ioreg and pmset. `--host-only` disables GPU queries while retaining GPU execution.

## Modes and focused replays

| Mode | G025 integrated comparison | Batch widths | Paired timing repeats |
|---|---|---|---|
| `--smoke` | 8 checked steps | 1–2 | 1 short pair |
| `--quick` (default) | 8 checked steps | 1–2 | 2 |
| `--full` | two continuous 320-step trajectories | 1–4 | 6 |

```sh
sh run.sh --quick --experiment pressure
sh run.sh --full --experiment batching --max-width 3
sh run.sh --quick --experiment fusion
sh run.sh --full --experiment validate --profile M1-full.profile.json --out M4-transfer.json
sh run.sh compare M1-full.json M4-full.json --out comparison.html
```

Available experiments are `all`, `memory`, `pace`, `pressure`, `workgroups`, `locality`, `fusion`, `batching` and `validate`. Isolated experiments omit unrelated phases. A plain validation with no input profile uses 128 threads. Everything except memory includes the reference gate. The JSON checkpoint updates between phases and batches. A HOLD includes the failing stage and error. Replays always start from known fields. Checkpoints are for inspection, not resuming an incomplete numerical trajectory.

## What each stage measures

1. **Discovery.** Records the native adapter, backend, device limits, available memory, OS, CPU counts, library versions and a digest of solver sources and fixture checksums. No host serial number is needed.
2. **Execution variability.** Replays G025 step 241 after restoring fields and draining uploads. In full mode it randomizes eight pauses from 0 to 250 ms in eight blocks. Both solver time and time including the wait are reported. GPU pass timestamps exclude transfer and inter-pass gaps. The fixed workload can reveal timing changes without changes in iteration count. Power samples are too coarse to attribute one individual dispatch to a frequency change.
3. **Memory.** Tests contiguous copies, indexed gathers, a multiply-add loop and a GPU copy with one concurrent CPU copying thread. Effective rates use logical bytes and nominal operations over completed submissions. These values include queue overhead and may reflect cache reuse. They are not physical DRAM counters.
4. **Workgroups.** Tests supported sizes from 32 through 512 on the largest binding for each of seven row kernels. Each trial redirects its output to scratch and checks against the original dispatch. Timed orders are randomized after warmup. A kernel must improve its median by at least 3% to displace 128. Dot reduction widths are checked separately because they change the summation tree.
5. **Locality.** Tests original, Morton, spatial block, reverse Cuthill–McKee and graph breadth-first ordering on the fine pressure matrix and two actual coarser multigrid matrices. It permutes both indices and vectors, preserves row summation order, and checks the result under the inverse mapping. These are three operator sizes from one airframe. Timing excludes permutation construction.
6. **Pressure.** Splits pressure dispatches into individually timestamped passes for one checked replay. Rows and call counts distinguish multigrid levels. Extra pass boundaries change timing, so use these for prioritization only. With no timestamp support, the detailed breakdown is marked unavailable. Separate tests measure dot reductions and fused versus separate matrix product and absolute residual. Only independent row widths enter the solver. Fusion, reduction changes and mesh reordering remain isolated.
7. **Batching.** One owner issues queue operations. Serial solves one lane at a time. Interleaved serves lanes in rounds with separate mappings. Batched combines readbacks into one mapping for the active lanes. Independent fields alternate between steps 241 and 1 on shared read-only G025 topology. Live host decisions can diverge and lanes can retire independently. The memory guard reserves 2 GiB plus per-lane headroom. Distinct airframe geometries would require additional storage. Compare strategies at the same width since odd widths have different workload mixes.
8. **Validation.** Baseline M5.28 and the M5.29.7 driver with the selected dimensions run independently. M5.29 paired gates check ten outputs, pressure convergence and cycle counts, SGS decisions and restarts. Blood provides independent residual, gradient and force checks. M527 checks the archived FP64 OpenFOAM trace. A full screen uses the final 80-step mean with limits of 0.10 N lift, 0.05 N drag, 0.004 N m moment and 0.0005 Cm. Passing G025 does not establish accuracy on unseen airframes. Timing repeats alternate default and tuned M5.29.7 on steps 1–4 and 241–244. A full hardware run recommends tuned widths only with a median paired speedup of at least 1.05 and wins in at least five of six pairs. The 32-case estimate excludes meshing, setup, additional flight conditions and reporting.
9. **Transfer.** The comparison command uses only the Python standard library and refuses incomplete reports, mixed modes, mixed experiments, different source digests or a mixture of CPU emulation and hardware. Ratios above one favour the second machine. To test transfer, run both local calibrations first, then pass each machine’s profile to the other with `--experiment validate --full --profile`. This deliberately tests the original proposed sizes even when the source machine recommended conservative defaults. Unsupported dimensions or incomplete profiles are rejected. Profiles are explicit replay inputs and never silently change the campaign.

## Development checks

With the dependencies available, run `python3 -B test_calibration.py` in M531. On Linux with Blood 0.0.28, Clang 19 and software Vulkan, `sh run.sh --smoke --software` allows CPU emulation. Such a report is marked FUNCTIONAL_ONLY, cannot qualify a hardware profile, and is unsuitable for predicting Apple GPU speed.
