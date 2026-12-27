# M4.4 decision | No geometry freeze

The fifth mesh invalidated the apparent drag plateau on grids 12–14. The 2% mesh requirement is unmet. No design iteration qualifies toward the two consecutive sub-2% gains. Retain the original and combined airframes as paired test articles. Neither receives endurance or trim credit.

## Same incidence, different lift

All entries are at 9° and 14 m/s. A check mark means only that the last two force windows passed. These are untrimmed comparisons.

| Design | Grid | Cells | End | Drag N | Lift N | Cm | Window |
|---|---:|---:|---:|---:|---:|---:|:---:|
| Round | 8 | 67001 | 320 | 12.444 | 40.722 | -0.0206 | ✓ |
| Round | 10 | 104679 | 320 | 13.214 | 38.440 | -0.1886 | ✓ |
| Round | 12 | 146647 | 560 | 12.546 | 35.584 | -0.1433 | ✓ |
| Round | 14 | 200886 | 320 | 12.394 | 33.590 | -0.0137 | ✓ |
| Round | 16 | 263720 | 480 | 11.895 | 35.257 | -0.1177 | ✓ |
| Both | 8 | 66458 | 320 | 12.216 | 35.964 | -0.1090 | ✓ |
| Both | 10 | 103625 | 320 | 12.637 | 37.033 | -0.1864 | ✓ |
| Both | 12 | 143901 | 560 | 12.110 | 34.999 | -0.1348 | ✓ |
| Both | 14 | 197262 | 320 | 12.162 | 33.215 | -0.0181 | ✓ |
| Both | 16 | 258213 | 480 | 11.744 | 32.570 | -0.1142 | ✓ |
| Mid | 10 | 103897 | 320 | 13.056 | 38.462 | -0.1952 | ✓ |
| Linear | 8 | 67001 | 560 | 11.930 | 27.179 | -0.1048 | Failed |
| Linear | 10 | 104679 | 560 | 11.982 | 27.580 | -0.1757 | Failed |
| Linear | 12 | 146647 | 560 | 11.600 | 33.649 | -0.1362 | Failed |

Linear is the higher-order baseline diagnostic. The latest two grids for each method give the following relative differences, with the finer value as denominator.

- Round drag changes by 4.20%.
- Both drag changes by 3.56%.
- Linear drag changes by 3.29%.

## Decision evidence

Both finalists passed the extended medium-grid 7° and 11° window checks. The earlier 0.29% ranking was based on unsteady endpoints. Neither that comparison nor the partial-drag screen can settle the choice. At grid 14, central tail pressure gave about 1.37 N on Round, compared with 3.79 N on grid 10. Pitch is especially sensitive to this long moment arm. The solver surface is present at both resolutions.

The current meshes do not reliably resolve the tail or preserve the force ranking at equal lift and zero pitch moment. The next meaningful test is an independently meshed tail and wake with local resolution sufficient to preserve the thin edges, followed by a matched-lift trim sweep. Verify wall treatment, domain size and time sensitivity before resuming the optimization counter. See README.md for assumptions and reconstruction instructions.
