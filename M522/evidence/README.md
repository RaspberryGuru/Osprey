# M5.22 local verification

These results come from a Linux x86-64 workspace. The live cases used the M5.20.1 CPU solver and OpenFOAM v1912 utilities directly. The compact engine in this release passed the standalone slab, 12,800-cell powered duct, surface and particle tests. The complete quick path also ran with the compact engine. The arm64 macOS checker cross-linked successfully. The target Mac, Docker Desktop and a full four-aircraft paired campaign still require benchmarking.

## Fresh OpenFOAM cases

* [Quick report](quick-linux.json) includes a 288-cell powered duct, G025 and optional storage probes. The warm duct reached the two-window criterion after 200 iterations. Relative to the 320-step cold control, mean lift changed by +2.96e−7 N, drag by +1.40e−8 N and pitch by −1.01e−7 N·m. The fixture tests software behavior. Its cost says little about the aircraft.
* On fresh G025, 450,532 cells and 2,803,368 directed faces, Blood checked pressure gradient, three velocity gradients and three convection components at iterations 4 and 8. The worst relative L2 error was 2.17e−13. Target boundaries and the original centre fields were checked on a second eight-step solve at −0.75° relative incidence. Final pressure reintegration differed from the logged pressure forces by less than 3.4e−12 N on both short solves.
* [The grid checks](grids.json) cover neutral geometry, initial elevator motion and the installed actuator loading. The listed powers are propulsion estimates for the initial thrust only. The initial condition uses the actual mesh and centre of gravity. For g004x0212 the stock volume mesher relocated 11 vertices by at most 0.329 mm to address four low-determinant cells before disk refinement. Standard mesh checks passed with extended concavity warnings.
* [The first cold operating point](center.json) records the independent 320-step reference and prefix diagnostics. The criteria first passed at 320. At that point the full-span effective lift was 40.090 N, drag 8.738 N and net pitch −0.03597 N·m. The direct trim residual still exceeded the limit. The next proposed point was 0.94125° angle of attack, 1.12662° elevator and 4.37730 N per disk. That proposal needs its own solve. The run shared its CPU with other mesh work. Timings are included for audit. The prefix checks use one trajectory. The adaptive trial runs actual restarts and can follow a different trajectory.

## Historical checks

[The predictor](predict.json) accepted 5 of 22 leave-one-out examples. On just those five, the mean absolute initial elevator error fell from 0.379° to 0.040°. It declined the other 17. This is a small interpolation check. The three designs in the paired trial are held out of that archive. For g005x0005 and g005x0002 the predicted starting angle, elevator and thrust each landed closer to the historical trim than the fixed seed. The more distant g004x0212 kept the fixed seed. Only the paired solver run measures how many trim iterations this saves.

[The archived replay](replay.json) checked 500 force windows on 125 terminal conditions from 25 previously eligible airframes. All 25 original scores were recovered. Stopping each archived trace at its first acceptable checkpoint or 320 preserved the ordering, with 91 of 300 pairwise gaps within one score point. Only four conditions could stop early, all at 280. That would save 160 of 40,000 iterations, or 0.4%, before restart overhead. Just one complete five-condition panel met the strict convergence criterion. The data came from GPU runs. They contain no separately rerun warm fields and no CPU speed measurement.

To reproduce that replay with the original ZIPs, use Python with NumPy and run from the repository root

```sh
PYTHONPATH=M522/runtime/engine python3 M522/replay.py \
    /path/to/gen-004-20261231T082858Z-1-001.zip \
    /path/to/gen-005-20261231T024643Z-1-001.zip
```

## Precision

The [Blood experiment](../blood/README.md) also tested two later snapshots from the older 446,280-cell mesh. The same trend appeared in the fresh quick run. On the latter, rounding only interpolation weights and displacements to FP32 changed relative L2 by up to 8.47e−8, with 21.2% potential input-byte savings. Rounding pressure and velocity alone produced up to 1.32e−6 with 3.7% savings. All variants exceeded the FP64 verification threshold. The byte reductions refer to the tested operators, excluding the rest of the solver. No variant stored a packed production field or advanced CFD in reduced precision.

[A later operator check](blood-terminal.json) used the same mesh and initial operating point at steps 8 and 320 of separate cold solves. The worst relative L2 at 320 was 1.66e−13 for FP64, 6.69e−8 when rounding weights and displacements, and 1.67e−6 when rounding pressure and velocity. These are errors in reconstructed operators. The pressure and velocity variables in the live CFD were never rounded.

## Regression checks

Thirty Python tests covered real restart and cold recovery on the duct, corruption checks, adaptive windowing, predictor exclusions, ranking and timing gates, gallery and trim sequencing, and checkpoint recovery after interruption. The panel orchestration tests use controlled synthetic loads. Six Blood unit tests covered the existing operators plus norms and rounding. The C bridge rejected seven malformed or changed inputs under sanitizer testing.
