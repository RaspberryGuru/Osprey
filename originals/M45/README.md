# Osprey M4.5 | Local tail and wake refinement

## Model

Round is the 206 mm M4.2 pod and straight wing. Both is the 184 mm pod with 2° washout. The saved source surfaces in metres retain the H-tail, fixed belly camera and parked rear rotor. The half-domain assumes symmetric flight at 14 m/s and 9° using kinematic viscosity 1.51e−5 m²/s, density 1.204 kg/m³ and full reference area 0.405 m². Pitch uses a 226.815 mm chord and reference (79,0,−52) mm. No elevator deflection, powered wake, cooling flow, surface roughness, crosswind or active controls. All steady forces are untrimmed.

New snappyHexMesh boxes cover the horizontal tail, trailing wake and inboard flow path. Relative to the general body, the horizontal tail receives two more subdivision levels (one quarter linear cell size). Nominal spacings are 2.93, 2.34 and 1.95 mm. The feed and wake regions are respectively levels 4 and 5, with the tail at 7. Five prism layers requested at expansion ratio 1.20 with relative final thickness 0.40. Reported mean y+ covers the entire body. The surface comes from a 1.6 mm voxel reconstruction. Refining the fluid mesh cannot recover geometric detail lost in that reconstruction.

The OpenFOAM v1912 steady SIMPLE SST cases use first-order upwind. results.csv records means over iterations 301–320, drift versus 281–300, final local continuity, and earlier averages. A pass requires under 1% drag and lift drift, absolute pitch coefficient drift below 0.002 and local continuity below 0.0001. grids.csv compares adjacent meshes relative to the finer result. Require less than 2% mesh sensitivity before counting two consecutive design gains under 2%. Each gain must be evaluated at equal lift with trim. Changing the grid is not a design iteration. paired.csv compares with M4.4 at the same background spacing, including changes to layer and meshing settings. tail.csv uses the final instantaneous pressure field and a mirrored central 580 mm of tail. The area check sums absolute vertical face area divided by twice the nominal projected area, so slightly over 100% is possible.

## Transient pilot and computing cost

Three independent pimpleFoam URANS starts from Round8 iteration 320 cover 0.4 ms each. They use backward time differencing, limitedLinearV momentum, two pressure correctors and one outer loop. Time stepping and spatial discretization both change at startup. Only about 0.4% of one nominal 1.35 m flow passage was simulated. Pressure adjustment dominates. The large differences at the common endpoint cannot be interpreted as converged drag, physical oscillation or a reliable temporal order. startup.csv uses CPU time scaled by (1.35/14)/0.0004, excluding setup and queue costs. These are extrapolations from short pilots on the smallest mesh. The 20 µs script also ran on two local MPI ranks (Replica). See the two coefficient histories. Scaling on other CPUs or more ranks is untested.

## Running the files

The analysis archive contains inputs, solver logs, coefficient histories, final wall pressure and analysis scripts. Run python assess.py, python diagnostics.py, python tailarea.py and python plot.py with NumPy, SciPy, VTK and Matplotlib. For regeneration use a clean folder and adapt env, solve, advance, wall and surface from the unpacked local Debian paths. Run bash run Round 8, repeat for Both and grids 10 and 12, then bash pilot. Use the dry-run case names in existing logs as reference. The independent checkpoint ZIP has the six meshes and iteration 320 fields.

For a portable parallel pilot extract the checkpoint ZIP on a compatible OpenFOAM v1912 CPU system (double precision, 32-bit labels). Source the site's OpenFOAM environment and use a fresh job directory name. From the extracted root run

```bash
python launch.py Round8 check20 20 0.00415 2
bash parallel check20 2
```

Arguments after the case are output folder, step in microseconds, requested nominal flow passages and CPU ranks. The example produces 20 steps. The script uses hierarchical decomposition and mpirun. For scheduler installations adapt the launcher and rank topology. This solver has no CUDA backend. To restart, retain processor directories and archive logs before rerunning. Set write intervals and end time to cover desired sampling endpoints. The source check showed Courant below 0.5 on the coarse grid at 20 µs, which must be rechecked on every mesh.

A production study needs startup discarded based on stationarity, several independent averaging blocks, matched physical windows on three time steps, mesh and domain checks, and uncertainty estimates on lift, moment and drag. A fixed duration alone cannot establish convergence. Results near the thresholds need an independent full-airframe trim sweep before any geometry selection.
