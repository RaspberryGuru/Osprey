# A07 M5.5 · Last verified results before the workspace disconnection

The numerical study remains open. The status page can become stale after a workspace disconnect. Treat it as a snapshot.

## Cruise screening

The comparison load is 37.33 N at 14 m/s. These are steady, unpowered, symmetric half-domain OpenFOAM results scaled to full span. The pitch reference is (79, 0, −52) mm in the CFD frame. The cambered pair uses a 2° fuselage angle, 5.99° added wing incidence, 2.5% chord additional camber and 3.42° added inner stabilizer incidence. Geometry was deformed for screening. Attached hardware may deform locally.

| Case | Grid | Lift N | Drag N | Pitch coefficient | Positive share of pressure lift |
|---|---|---:|---:|---:|---:|
| Original 0° | N6 | 5.39 | 6.11 | +0.0182 | 4.5% |
| Original 1° | N6 | 9.50 | 6.13 | +0.0224 | 6.8% |
| Original 2° | N6 | 13.60 | 6.23 | +0.0259 | 7.8% |
| Original 8° | N6 | 37.50 | 8.51 | +0.0268 | 17.0% |
| Original 8° | N8 | 36.66 | 7.73 | +0.0430 | 16.3% |
| Original 8° | N10 | 37.57 | 7.47 | −0.0004 | 16.3% |
| Cambered pair 2° | N6 | 37.48 | 8.24 | −0.0005 | 17.6% |
| Cambered pair 2° | N8 | 36.29 | 7.33 | +0.0229 | 16.9% |
| Cambered pair 2° | N10 | 36.94 | 7.01 | −0.0110 | 16.9% |

The last two candidate grids agree to about 1.8% in lift. Drag differs by 4.4% and pitch by 0.034, exceeding the 2% and 0.01 limits. The candidate needs a matched lift and pitch check. The comparison does not establish a drag saving at trim.

## Time-step study

The original M5.4 N6 grid used 252,526 cells. The one-second upwind runs averaged all samples over the last 0.4 s. At 2, 1 and 0.5 ms the drag means were 9.163, 9.221 and 9.322 N, lift means 34.500, 34.596 and 34.609 N and pitch coefficients +0.03622, +0.03836 and +0.04098. Both successive pairs passed the numerical load thresholds. Peak Courant number reached 12.88 even at 0.5 ms. Do not transfer that result to the new meshes or the limited scheme.

## Remaining work

Verify checkpoint integrity and finish the finer mesh, limited-scheme and transient studies. Recheck the adjusted 2° geometry. Keep the GPU design search on hold until reference loads and perturbations can be reproduced.
