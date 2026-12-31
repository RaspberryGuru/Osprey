# Osprey M5.22 · Apple Silicon CPU benchmark

The question is whether a complete 15 m/s airframe evaluation finishes sooner while giving the same trim and design decisions. The reference runs the powered M5.20.1 OpenFOAM v1912 solver at 320 SIMPLE iterations per condition. The trial uses the same solver in FP64 with guarded warm starts, adaptive stopping and a predicted first trim when there is local support. **Blood checks operators on evolving fields. OpenFOAM still advances the solution.** No GPU, Metal, Colab, background campaign or automatic promotion.

## Run on an M1 Pro

Use macOS 15 or newer, Docker Desktop in native Apple Silicon mode, and Xcode Command Line Tools. Keep the M5216 folder in the same checkout. From the repository root, start with

```sh
git pull --ff-only
run="$HOME/Osprey-M522/m1-01"
BLOOD_WORKERS=6 OSPREY_PRECISION_PROBE=1 sh M522/run.sh quick "$run"
```

The last line prints the path to `checks.json`. The precision option rounds **copies** of operator inputs after the FP64 check. All CFD fields remain FP64. The quick run generates G025, so allow time for meshing. It can spend several minutes between messages. To compare complete runs, use the same output directory

```sh
sh M522/run.sh pair "$HOME/Osprey-M522/m1-01"
sh M522/run.sh full "$HOME/Osprey-M522/m1-01"
```

Each command can run independently with a new output path. With one path, each completed stage is reused. Use a new path for a fresh measurement, a different solver or changed source. Use `smoke` with a separate directory for a small installation test.

| Mode | Work done from an empty directory | What to share |
|---|---|---|
| `smoke` | Powered 288-cell duct, cold vs warm, Blood compared at 20 and 40 | checks.json |
| `quick` (default) | Duct, fresh G025, snapshots at 4 and 8, 8-step warm −0.75° probe and gallery | checks.json |
| `pair` | Quick checks and two complete G025 evaluations | report.json |
| `full` | Pair plus three held-out designs in both arms | report.json |

The two short runs test the software. Their fields are still developing. Do not use those images, forces or tiny-case timings to select an aircraft. One complete pair cannot establish rank preservation. On a machine taking about 392 seconds for one condition, twelve conditions alone would take roughly 78 minutes. Allow additional time for independent meshes, gallery generation, checks and retries. The full comparison can take several hours. Leave the Mac plugged in and prevent sleep for an uninterrupted run.

### Isolation and recovery

* Docker uses the existing `osprey-m5201:local` image, or builds the included [minimal runtime](runtime/README.md) if neither supported image is installed. Set `OSPREY_IMAGE` to select a compatible M5.20.1 image built under a different name. No Compose dependency. No dashboard container is started or stopped. No campaign volumes are attached.
* Allow several GB of free Docker disk for scratch, more for a clean build. The host briefly holds about 0.5 GiB for the G025 operator check. Those two files are removed after acceptance. Only source and small diagnostics are tracked. The Mac uses Blood 0.0.28 on PATH or temporarily downloads and checks the official arm64 compiler. `BLOOD_WORKERS` sets 1–6 **native checker** workers, default 2. The serial CPU solver gets the same resources in both arms. Keep other heavy workloads idle.
* A completed reference or trial is a resumable checkpoint. The per-condition files inside an unfinished arm are diagnostic. If interrupted, rerun the same command and path. A stale writer lease expires after three minutes. A change to code, binary or image prevents combining measurements. After changing source or numerical settings, choose a new folder.
* `report.json` is updated after each completed pair. `complete` must be true for the requested mode. `comparisons` records both arms' conditions, absolute loads, guard bands, deltas, rejection reasons, trim seeds, timings and retries. The final steady gallery contains `pressure.webp`, `wake.webp` and `paths.json`. A failed gallery stops the comparison so the two arms must do the same work.

## Experiments

| Milestone | Implementation and controls |
|---|---|
| 5.22.1 | [Airframe](airframe.py) builds a fresh checked neutral mesh per arm, installs the same disk load, solves up to four centre points, then checks angle of attack ±0.75° and elevator up to ±2° around the final trim. It audits disk force, independently integrates final wall pressure, checks duct flow and uses the production M5.20 scoring and gallery. |
| 5.22.2 | [Field reuse](flow.py) is limited to the two same-centre angle probes. Each receives the centre's internal U, p, k, omega and nut. Target boundaries are regenerated and flux is rebuilt. The original centre stays immutable. Hashes cover mesh addressing and points, mass, source, dictionaries, solver and fields. Elevator or thrust changes start cold. A bad or unsettled warm attempt gets one full cold retry. Its time counts. |
| 5.22.3 | Check at 200, 240, 280, 320. Require two full 80-step windows. Both the absolute change of means and the four 20-step block spread within each window must be at most 0.05 N lift, 0.01 N drag and 0.002 N·m pitch. Peak local continuity over those 160 steps must be ≤ 0.001. Checkpoint restarts have a cost and can change numerical trajectories. A capped result can be compared for screening but cannot qualify if a final condition is unsettled. These are steady iterations, not physical seconds. |
| 5.22.4 | [Predictor](predict.py) uses up to three nearby historical balanced observations and the local M5.20 Jacobian for small mass/CG changes. It declines sparse, conflicting, aliased or out-of-range inputs. The frozen 22 records exclude all benchmark designs. G025 always uses the original seed. Only the starting point changes. Every proposed trim requires direct CFD. |
| 5.22.5 | [Blood](blood/README.md) verifies limited gradients of p and U and bounded upwind convection on all cells at two distinct evolving checkpoints. The native check must pass before the measured evaluations. No replacement of the pressure, turbulence or momentum loop. The optional FP32 sensitivity trial measures rounding error and byte counts only. |
| 5.22.6 | [Paired comparison](metrics.py) alternates arm order, uses one active condition, records all retries and compares the sorted eligible-first order, flags, power, score, residuals and trim. The ratio uses total serial wall times across equivalent work. Startup, compilation, native shadow checks and final report formatting are excluded. This estimates serial evaluation throughput, not the speed of a four-worker campaign. |

The held-out panel contains a nose duct, an unvented design with fins and a twin duct from another architecture. They were selected for diversity and historical trim feasibility. The first two have supported seed predictions. The third deliberately tests fallback. This is a small regression panel, not a random population.

### Interpreting the decision

The initial screening limits are engineering choices. Compare corresponding points at each arm's own trim. Absolute differences may reach 0.05° angle of attack, 0.10° elevator, 0.03 N per disk, 0.10 N lift, 0.05 N drag, 0.004 N·m pitch, 0.0005 Cm, 1 W and 0.5 score points. Both arms must have matching inputs, complete panels, balanced centres, consistent flags, and settled final conditions. A score gap ≤1 point in either ordering is unresolved because both scores can move. Any inversion, unresolved pair or missing evidence keeps the qualified speedup empty. The target is 2×. A ratio below 1 means the trial took longer.

A comparison pass addresses repeatability for the tested numerical scheme. The standard meshes can carry extended concavity warnings. Those warnings, actuator-disk assumptions and the steady turbulence model still limit physical interpretation.

See [local validation](evidence/README.md) for results and [the replay audit](replay.py) for a reproducible check against the two earlier generation exports.
