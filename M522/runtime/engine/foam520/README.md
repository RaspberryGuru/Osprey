# Prescribed acceleration for OpenFOAM v1912

This CPU solver modifies the upstream SIMPLE momentum equation in two places. It reads a mandatory static field from `constant/diskAcceleration` and adds that field to the right-hand side of the U equation alongside the existing fvOptions source. This occurs before under-relaxation, constraints, and the momentum predictor. OpenFOAM then includes the acceleration in the matrix's explicit source, which enters `UEqn.H()`, `HbyA`, the pressure equation and the final velocity correction. No second forcing term is applied after pressure correction.

The input is a volVectorField with dimensions `[0 1 -2 0 0 0 0]` in m/s². It describes force on the air per cell divided by cell volume and air density, ordered exactly like the mesh. The startup line **Disk acceleration integral** reports the vector volume integral in m⁴/s². Multiply by density for force on the modeled fluid domain in newtons. The OpenFOAM forces object on the body patch measures the airframe surface load. Include the opposite disk reaction exactly once when assembling net aircraft force and moment.

## Build and test

Use Linux with OpenFOAM 1912.200626 libraries and utilities, the GNU C++ compiler, GNU tar with bzip2, Python 3 and NumPy. The tested ABI is little endian x86-64 with 64-bit scalar and 32-bit label. Activate the solver environment first. Set `FOAM_LIBBIN` to the absolute directory containing libfiniteVolume.so if it is not the first directory in LD_LIBRARY_PATH or /usr/lib. In this solver directory run

```sh
python3 build.py
python3 test_slab.py
```

The optional first argument to build.py is a local copy of [Debian's pinned upstream source archive](https://deb.debian.org/debian/pool/main/o/openfoam/openfoam_1912.200626.orig.tar.bz2). Otherwise the script downloads the archive and verifies its SHA-256 from the [Debian source descriptor](https://deb.debian.org/debian/pool/main/o/openfoam/openfoam_1912.200626-1.dsc), stages a subset of the source in a temporary directory and compiles an executable named `ospreySimpleFoam`. The installed runtime libraries must be from the compatible release. Run cases with those same libraries active.

The smoke test first compares serialized velocity and pressure fields from stock simpleFoam and the modified solver with a zero source. A straight, slip-wall, constant-area duct then receives a uniform axial source over an eighth of its length in each direction separately. For steady one-dimensional flow the kinematic pressure increment equals the integral of acceleration over streamwise distance. With ±16 m/s² over 0.125 m the target is ±2 m²/s². There are 64 × 4 × 4 cells and 90 SIMPLE iterations. See slab-verification.txt for results. Small local velocity variation at the discontinuous slab edges remains measurable.

This test checks source sign, units and scale. It does not establish airframe mesh convergence, swirl mixing, rotor feedback, blade-resolved loads or installation efficiency. The GPU Vela solver was not modified.

OpenFOAM simpleFoam is copyright © 2011–2017 OpenFOAM Foundation, licensed under the [GNU GPL version 3 or later](https://www.gnu.org/licenses/gpl-3.0.html). The Osprey M5.18.3 patch in patch.py is provided under GPL-3.0-or-later. The build preserves the upstream license notice.

## M5.20 adapter

The Docker build compiles for the container's native architecture. This source uses the same v1912 FP64 ABI on little-endian Linux. The x86-64 replay was run locally. An Apple Silicon build should run its own checks before a campaign. Keep the command's working directory in the project root.

```sh
OSPREY_SOLVER=/usr/local/bin/ospreySimpleFoam python3 engine/foam520/test_slab.py
python3 engine/test_native520.py
```

The second check solves an actual 12,800-cell SST duct with a prescribed acceleration. It verifies the disk integral, binary fields, body forces and pressure-only moments about the specified centre of gravity. Passing it establishes solver plumbing. Three iterations are too short for a physical performance estimate.

Each candidate's disk force uses the same nonuniform per-cell acceleration map as the M5.19 implementation. The CPU adapter writes it to a standard binary OpenFOAM field and checks the acceleration field's volume integral against target thrust divided by density. The shared diagnostics project pressure and viscous forces into lift and drag and mirror half-domain results. No GPU or on-the-fly compilation is required.

For an optional regression run, supply a path to the old M5.18.3 working directory containing the complete `reference/` mesh and `ten/` case. Only the read-only source mesh and stored records are used. The temporary replay directory is removed after the test.

```sh
python3 engine/test_native520.py /path/to/m5183
```
