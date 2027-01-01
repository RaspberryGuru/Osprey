# Osprey M5.34 · one miniature generation

Run from the Osprey repository root on branch `m5242-pillow-talk` with macOS 15+, native Apple Silicon Terminal and Xcode Command Line Tools.

```sh
git pull --ff-only
caffeinate -i sh M534/run.sh --full --out "$HOME/Osprey-M534-01"
```

Use the same command and directory after interruption. Select a fresh folder for a new timed run. Allow about 2 GB of free disk for fields and bootstrap files. The existing M529 bootstrap builds Blood 0.0.28, uses native wgpu 0.31.1 and supplies Python 3.11–3.14 and dependencies if needed. No Docker, browser tab, OpenFOAM installation or remote machine is required on the Mac. One local GPU, one case in memory. The run exits after one generation.

Share `Osprey-M534-results.zip` in the printed directory. It contains the report, mutation parameters, traces and rankings. The large field files stay local. Each condition saves a restart after its first and second screening segments. An interrupted segment repeats from the last completed segment. Final conditions save their trace when they settle or reach the cap. Restart is tied to source, software versions, device, mode, geometry and operating point. A resumed run reports session timing separately. Do not run two processes in the same folder.

## What is timed

1. **M5.34.1** On multigrid levels with at least 32,768 cells, compute the diagonal-scaled residual and the prolongated correction once per row per cycle. Reuse in the neighbor sums. Smaller levels retain the original kernels.
2. **M5.34.2** Fuse continuity accumulation with pressure relaxation, and the bounded k copy with turbulent viscosity. Keep the original order of dependent passes.
3. **M5.34.3** Exact checks on owner, neighbor and patch arrays allow CPU topology and coloring reuse. Cache one set of mesh coefficients and wall distances for identical point coordinates in the private immutable topology. Rebuild the pressure hierarchy from cold flow for each case setup. Recompute all solution-dependent coefficients. No cross-design flow reuse.
4. **M5.34.4** Pack face direction and boundary flags for momentum and scalar assembly. Drop boundary branches in internal adjacency gathers and specialize the velocity and scalar sweeps. Skip inactive sweeps. One independent Blood gradient, force and pressure check at each segment start and end, plus final-stage 40-step boundaries.
5. **M5.34.5** Use two successive differences between 40-step means, the range across eight final ten-step blocks and continuity for adaptive stopping at 200, 240, 280 or 320. See selection.py for thresholds. These are numerical screening heuristics. A cap alone never passes the final screen.
6. **M5.34.6** Five deterministic mutations start with three elevator conditions through 120 steps. Continue four to 160 and two to adaptive completion. The best eligible-first score survives. For the final slot choose the most geometrically distant candidate in the same eligibility class within three points of the cutoff. Finalists also run incidence ±0.5° and a separate lift and pitch trim trial. This is 21 condition jobs and 39 segments, at most 5,160 measured solver iterations excluding setup and reference work. Earlier stages can advance HOLD candidates to collect evidence. A final HOLD is never reported as eligible.
7. **M5.34.7** Full mode compares eight matched cold and restarted G025 samples, times stock/trial/trial/stock, then checks the selected solver over 320 continuous steps against archived OpenFOAM FP64. This preflight is outside `generation_wall_s`. The generation timer includes creating and deforming cases, solver setup, cold hierarchy warmups, numerical checks, field saves, ranking and stage exports. `solver_s` is a subset. `session_s` also includes preflight, excluding shell bootstrap and final packaging. Reported speedup on the paired samples applies to those samples only.

## Interpretation and options

This benchmark uses smooth volume deformation on the 450,532-cell powered G025 half mesh. It tests a narrower nose, reduced aft pod height, outer-wing washout, a combination of all three, and an opposing nose/twist combination. The three parameters are fractional local width change, fractional height change and degrees of twist. The elevator moves incrementally about the archived hinge. The mesh guard checks positive volumes, bounds relative to G025, and unchanged disk support. Full remeshing, changing topology, changes in payload/CG, propeller retrimming, yawed flow and the viewer are outside this timing measurement.

At 15 m/s use the G025 fixed disk field, 4.39253 N per tractor, 4.10478 kg and archived CG. The six conditions share this model. The local 2×2 trim fit targets lift and pitch. Axial error is evaluated independently. A bounded or unresolved fit cannot pass. The provisional 55/25/20 score uses balance, an elevator response and travel proxy, and drag. It is separate from any production selection policy. A successful run can have no eligible aircraft.

- `--quick` uses three candidates and caps of 40/80/120 for pipeline checks. `--smoke` exercises a short two-geometry restart. Neither qualifies designs.
- `--solver compact` retains stock pressure transfers with optimized transport and fusion. `--solver stock` uses the original numerical path for a control. Use separate output directories. Every mode keeps numerical checks. There is no silent fallback.
- `--software` permits CPU Vulkan for Linux functional checks. Run `python3 -B M534/test534.py` with the benchmark dependencies for deterministic tests including simulated control and ranking traces.

## Local evidence

Software Vulkan on Linux passed the eight paired G025 checks and a two-geometry restart. The first four load and continuity rows for the restarted cross case matched uninterrupted execution exactly. All 15 initial deformations had volume ratios within 0.863–1.137 and unchanged disk cell centroids and volumes. A matched initial-field cache test reproduced the fresh build at a different incidence.

`cross40.csv` compares a fresh powered OpenFOAM v1912 FP64 run with the optimized WebGPU FP32 solver. The cross case used α = 0.891209°, elevator = +3.274566°, standard checkMesh passed. Mean differences over steps 31–40 were +0.10947 N lift, +0.01411 N drag and +0.00134 N·m pitch. The startup trace is still moving. It cannot establish convergence or validate a ranking. The full Apple Silicon generation, paired speedup and continuous reference gate must be measured on hardware.
