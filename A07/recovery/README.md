# A07 recovery scripts

Reconstructed from the recorded definitions and analysis output. The original working directory was unavailable at backup time. These files have not been executed as a set. Use an empty output directory and run Python with assertions enabled. Keep recovered exports separate from any original files that become available.

## Cruise analysis

From the repository root run `python A07/recovery/cruise.py` with NumPy installed. This reads the archived M5.5 steady CSV. The four-point linear fit is a local screening model with no spare observations to estimate fit error. It targets 37.33 N and zero pitch coefficient at a fuselage angle of 2°.

Using the rounded inputs, the expected wing and stabilizer changes are 7.499° and 5.350° for zero additional camber, then 5.993° and 3.419° for 2.5% additional camber. Both grid comparisons should fail the combined load change check. Differences use the coarser grid as the denominator.

The function `move(xyz, 5.99, 0.025, 3.42)` returns the deformed coordinates of the cambered candidate. Supply an N × 3 array in metres in the aerodynamic frame. The function also moves nearby hardware. Check for distorted cells and collisions before using any deformed mesh.

## Geometry recovery

1. Run `exterior.py` with CadQuery and NumPy from an empty working directory. The expected full span is 1800 mm, with three solids including the separated rudders and about 29,679,695 mm³ enclosed volume. Inspect the STEP round trip. The BREP extends 50 mm past the symmetry plane for meshing.
2. In the same working directory run `surface.py` with Gmsh and NumPy. The local size target reaches 0.10 mm at selected wing edges. This surface target does not guarantee that the CFD volume mesh resolves those features. The reference extended surface had 640,654 triangles, 1.117708 m² area and 0.02116348 m³ signed volume. Counts can vary with mesher versions. Inspect normals and intersections as well as the aggregate checks.
3. The STL and NPZ coordinates are in metres. Use the NPZ arrays `xyz` and `faces` to retain double precision and connectivity. The STEP and BREP use millimetres.

This snapshot stops at the surface mesh and the screening calculations. Reproducing the CFD runs still requires the volume mesh setup, refinement controls, solver dictionaries, initial conditions and run scripts. See the [study notes](../README.md) for the recovered conditions and limits.
