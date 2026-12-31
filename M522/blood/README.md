# M5.22.5 · FP64 validation and storage sensitivity

OpenFOAM v1912 still advances SIMPLE. The native CPU check reads two solver writes on the same mesh before the comparison runs. It requires distinct iteration numbers and a change in the field or flux arrays. A missing or malformed checkpoint fails the check.

The Docker exporter runs `postProcess` on private copies of the fields. It gets limited gradients directly from `grad(p)` and `grad(U)`. For bounded convection, it selects the upstream cell in OpenFOAM face order, uses native face values at the boundaries, and evaluates each component as `div(phi U_upwind) − U div(phi)` with OpenFOAM's divergence operator. Blood independently uses the directed cell rows, applies the limiter and assembles the bounded upwind matrix. This comparison covers the symmetric half-domain boundary scheme. It excludes the pressure solve, turbulence model, forces and overall convergence.

`check.c` maps the exported arrays read-only and dispatches the existing M5.21.6 kernels and new Blood reductions. The FP64 gate checks every cell. Each of four gradient fields and three convection components must have relative L2 error ≤ 1e−9 and maximum absolute component error ≤ 1e−5 in its native units. An identically zero reference requires an exact match.

## Optional precision experiment

Set `OSPREY_PRECISION_PROBE=1` on the M5.22 launcher for a fresh run. With an existing directory of two to eight exported `.bin` files, the standalone command from M522 is

```sh
OSPREY_PRECISION_PROBE=1 sh blood/run.sh /path/to/checkpoints 2
```

After the mandatory FP64 check, Blood rounds one input group at a time to FP32, widens it back to FP64 and repeats the same operators. Each trial starts from the original fields. Compare `blood.json` with `sensitivity.json`. The regular benchmark removes temporary frames after verification.

### Measured on Linux x86-64

These results use Blood 0.0.28 with two workers and powered G025 steps 240 and 245, each with 446,280 cells and 2,777,107 directed faces. The table shows the worst relative L2 across all seven fields and both snapshots. The denominator for possible savings is 209,509,264 bytes of kernel inputs, excluding references, output arrays and other solver storage.

| Rounded group | Potential input savings | Worst relative L2 |
|---|---:|---:|
| FP64 control | 0 | 2.01e−13 |
| Face area vectors | 15.9% | 2.83e−7 |
| Interpolation weights | 5.3% | 3.36e−8 |
| Face displacements | 15.9% | 6.12e−8 |
| Weights and displacements | 21.2% | 6.23e−8 |
| Areas, weights and displacements | 37.1% | 2.89e−7 |
| Inverse cell volumes | 0.9% | 2.70e−8 |
| Directed fluxes | 5.3% | 2.72e−8 |
| Pressure and velocity | 3.7% | 1.61e−6 |

All eight FP32 variants exceeded the FP64 comparison tolerance. Weights and displacements offer a useful next experiment at 42.4 MiB of potential savings. Keep the pressure and velocity state, area vectors, fluxes, residual reductions and forces in FP64. Before enabling any mixed mode, test actual packed loads on Apple Silicon and run paired trajectories through trim and candidate ranking, including difficult near-ties.

This experiment isolates storage rounding. The scratch arrays themselves stay FP64. It cannot establish a speedup, bandwidth change, force error or change in ranking. The two steps come from one trajectory. Fresh pilot steps can give different errors.
