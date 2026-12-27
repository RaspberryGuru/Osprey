# Osprey M4.5 decision

**No design freeze.** All six steady cases passed the short-window checks. Neither finest grid pair passed the 2% drag requirement. The design convergence counter remains at zero. No equal-lift trimmed improvement has been demonstrated.

| Shape | Tail cell mm | Cells | Lift N | Drag N | Pitch coefficient |
|---|---:|---:|---:|---:|---:|
| Round | 2.93 | 156,956 | 41.62 | 12.60 | −0.0083 |
| Round | 2.34 | 267,595 | 37.96 | 12.87 | −0.1174 |
| Round | 1.95 | 395,602 | 35.41 | 12.56 | −0.0963 |
| Both | 2.93 | 156,121 | 36.22 | 12.25 | −0.0910 |
| Both | 2.34 | 265,830 | 36.36 | 12.25 | −0.1033 |
| Both | 1.95 | 392,893 | 35.96 | 11.74 | −0.0471 |

At 14 m/s and 9°, the combined geometry on the finest mesh produces 0.82 N less drag and 0.55 N more lift. Both lifts fall short of 37.33 N. The pitch imbalance and mesh effects preclude ranking at trim. Round changes 2.47% in drag and 7.22% in lift on refinement. Both changes 4.32% and 1.10%. A 0.043% change between the two coarsest Both meshes did not persist. The steady solver reaching a fixed point does not resolve these discrepancies.

Central tail projected area is within 1.1% of nominal for all six meshes. On the last two, its vertical pressure contribution changes from 2.73 to 2.82 N on Round and from 2.47 to 2.06 N on Both. This points to flow and loading sensitivity even with similar area. On the finest Round mesh the body y+ spans 0.60 to 445. Better local geometry alone did not ensure uniform near-wall resolution.

## Transient results and compute

The three time steps reached the same physical time, 0.0004 s. Peak Courant numbers were 0.251, 0.471 and 0.879. The final startup forces differed strongly, so none are used for design. No time-averaged result is available. A reference passage of 1.35 m at 14 m/s takes 0.0964 s. From the measured coarse case the cost of one such passage across the three step sizes is about 7.47 serial CPU-hours. Ten passages per step per design would total about 149 CPU-hours for two designs on the coarsest grid alone, before further spatial checks. This is an illustrative workload, not an assertion that ten passages guarantee convergence. A second MPI run at 20 µs on two ranks reproduced the serial endpoint within 0.001% for lift and drag.

Use the checkpoint archive for continued CPU runs. First resolve the startup transient on one geometry, verify stable block averages and test time-step sensitivity. Increase spatial fidelity independently at the leading edges, thin control surfaces and separated wakes. Do not transfer the pilot endpoint to the heuristic or use these forces for endurance. The current OpenFOAM build does not use an H100.
