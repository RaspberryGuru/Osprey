# Cruise disk source adapter

The two front rotors use annular thrust and shaft torque from the propulsion engine. This adapter spreads those loads over supplied fluid cells in their original order. It is a one-way, prescribed source for future powered-flow tests. It does not run a flow solver or estimate hover safety.

## Use

Python 3 and NumPy are sufficient. Use fluid cell centres in metres and cell volumes in cubic metres. Exclude solid, ghost and duplicate cells. Prepare the whole mesh together before partitioning.

```python
import json
from pathlib import Path
import numpy as np
from disk_source import map_disks

cfg = json.loads(Path("disk.json").read_text())
np.savez("mesh.npz", centers=centers, volumes=volumes)
fields = map_disks(cfg, centers, volumes, thickness=0.020)
```

For the command line, supply a new output path. The default slab is 20 mm thick in total.

```sh
python disk_source.py disk.json mesh.npz sources.npz --thickness 0.020
python test_disk.py
python test_disk.py disk.json
```

The input JSON contains a positive air density `rho` and a nonempty `disks` list. Each disk has a unique `id`, `center` in metres, `spin` of +1 or −1, nonnegative `thrust` in N, nonnegative `torque` in N·m, and a list of `rings` in increasing radius. Each ring has `r0`, `r1` in metres and its integrated `dT`, `dQ` contributions. A locally negative contribution is allowed. The sums must agree with the disk totals before applying spin. Keep full floating-point precision when exporting.

The CAD frame has +X aft, +Y starboard and +Z up. The disk plane is YZ. For a fluid cell at offsets (x, y, z) from a rotor and radius r, the axial direction is (+1, 0, 0) and the tangent for positive spin is (0, −z/r, y/r). Positive thrust transfers momentum downstream. Airframe reactions have opposite signs. Motor or ESC electrical losses do not contribute shaft torque.

## Output

| Field | Meaning |
| --- | --- |
| `force_N` | Integrated force on each cell of fluid, N |
| `force_density_N_m3` | Force divided by cell volume, N/m³ |
| `acceleration_m_s2` | Force density divided by air density, m/s² |
| `disk_index`, `ring_index` | Zero-based indices in input order. Unloaded cells have −1. |
| `diagnostics_json` | NPZ string of per-disk and per-annulus conservation checks. The Python API returns this as the list `diagnostics`. |

The first three arrays have shape (N, 3). Choose **one** field according to the solver equation and whether the right-hand side is volume integrated. Do not multiply or divide by cell volume or density twice. The NPZ also includes `rho` and `thickness_m`. Verify the solver's sign, dimensions and ordering on a controlled case before using an aerodynamic result.

## Mapping and checks

The radial rule assigns each centre to a half-open ring [r0, r1). The centreline is excluded. For total thickness h each volume V receives an initial weight proportional to V cos²(π x/h), with support inside |x| < h/2. Two positive quadrature corrections minimize relative entropy to these weights. The axial weights have zero mean x, y and z. The swirl weights have zero mean x, y/r, z/r, xy/r and xz/r. These constraints remove spurious transverse force and off-axis moments from uneven cell placement.

Normalized axial weights receive dT. Swirl weights receive spin × dQ divided by their weighted mean radius. The vector sums therefore target (dT, 0, 0) and (spin × dQ, 0, 0) about each rotor centre. The adapter audits every loaded annulus and the full rotor. It rejects missing or one-sided support, fewer than 12 centres in a loaded annulus, gaps over 90° in azimuth, excessive redistribution, inconsistent data and shared source cells. It never silently borrows load from adjacent rings.

The quadrature volume ratio in diagnostics compares the weighted available volume with the analytical disk-slab integral. It should be near one on a well-resolved volume mesh. Review large departures and perform resolution and thickness sweeps. A conservative total alone cannot establish flow accuracy. A useful starting point has several cells across each radial strip and axial slab. No universal mesh size is assumed.

## Verification and limits

The bundled deterministic test uses two synthetic 9-inch disks with 24 annuli each, nonuniform spacing, skewed cell centres and variable volumes. Both have artificial targets of 4.17 N and 0.108 N·m, opposite spin. On the local run 83,256 cells were active. The worst annulus errors from independent vector integration were 1.12 × 10⁻¹⁵ N or less and 2.29 × 10⁻¹⁷ N·m or less. Last digits vary by platform. The test also checks the NPZ round trip, refuses overwrites and checks seven invalid inputs. Passing an exported JSON to the test repeats the mapping with the actual annular loads on a generated mesh.

The source enforces force and angular momentum. It does not impose shaft power on the flow, prescribe downstream speeds, resolve individual blade wakes or update the propeller with local inflow. No solver-specific import or coupled CFD validation is claimed. For a powered CFD balance, keep the airframe wall loads separate from the disk reaction. Avoid adding a second artificial propulsive force to a balance that already includes the reaction.
