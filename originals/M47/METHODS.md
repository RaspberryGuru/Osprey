# Osprey M4.7 | Wing root CFD

## What changed

A06 and H60 are the M4.6 references. This directory includes the archived force histories, mesh checks, wall pressures and STL inputs from their 6° and 9° runs. Both were processed again with the same analysis as the new runs. H60 combined the original roots with the lowered flight module by overlapping solids. A07 uses the actual integrated roof and lower shoulder geometry from the reviewed model. The common sealed pod loft closes the service seam. The lower shell is included because it carries part of each fairing.

R50 starts with the A07 mesh. Before the other hardware is added, a rolling sphere with **50 mm radius** fills the concave junctions on the joined wing centre and fuselage. The radius was chosen to give the blend a footprint of several cells at the available resolution. This is one test radius. A smaller radius would need a finer grid. The algorithm is a three-dimensional spherical closing by Euclidean distance transforms on the 1.6 mm raster. It rejects disconnected additions smaller than 250 voxels and limits the operation to the inboard region. The centre plane is extended by reflection for this operation. Internal passages are filled when sealing the airframe. The exterior approximates a tangent fillet. Rasterisation and surface smoothing prevent a guarantee of exact CAD tangency. R50 has no revised mass, structural model or service joint.

All inputs use metres in OpenFOAM. The vertical coordinates of the A07 CAD are shifted up 60 mm to put the flight module in the M4.6 frame. The common moment reference is (79, 0, −52) mm in this frame. The belly camera is at 45°. The front propellers, GNSS and internal equipment are excluded. The rear propeller is stationary. The model includes the skids, mounts, tails and booms. There is no powered flow, trim input, gust, sideslip, transition model, cooling flow or print roughness.

## Flow solution

OpenFOAM v1912 simpleFoam, incompressible steady k–ω SST, first-order bounded upwind, wall functions, 14 m/s, 1.204 kg/m³, kinematic viscosity 1.51 × 10⁻⁵ m²/s. The starboard half-domain has centreline symmetry. Reference area on the half is 0.2025 m² and full-aircraft forces use qS = 47.78676 N. Pitch coefficient uses a 0.226815 m reference chord and the +y axis. The full-aircraft lift target is the previous 37.33 N comparison load. It has not been updated for the extra material.

| Grid | Nominal body spacing | Tail spacing | Incidence |
|---|---:|---:|---|
| 8 | 11.72 mm | 2.93 mm | 6°, 9° |
| 10 | 9.38 mm | 2.34 mm | 6°, 9° |
| L8 | 11.72 mm with 5.86 mm in the root box | 2.93 mm | 8° only |

The L8 box runs from (−235, 41, −92) to (378, 139, 33) mm. Its extent covers the principal shoulder, with the 8-grid background and tail. Cell sizes are targets before snapping and prism layers. These grids do not establish grid independence. Geometry distances in root_geometry.csv use triangle centroids on the first surface in this box and nearest points on the second, weighted by the first surface area. The first three rows compare sealed input STLs. The remaining rows compare solver wall surfaces. These are one-way distances. Snapping, rasterisation and decimation can perturb surfaces beyond the modified area.

Each incidence starts independently. Both angles for a shape on a given grid share one volume mesh. Reference runs ended at 320 SIMPLE iterations. New runs use 160 iterations with a force-window check. The last 20 samples are averaged and compared to the preceding 20. The screening limits are 1% for drag and lift, 0.002 absolute change in pitch coefficient and 0.0001 final local continuity error. Check forces.csv and local.csv for solver residuals, stability flags and mean y+. window_sensitivity.csv repeats the comparison at common end points including 160. Iterative stability cannot detect spatial or model bias.

## Analysis

matched.csv interpolates linearly in lift between 6° and 9° for each shape and grid. A positive value in differences.csv means the test has more drag. Power means airspeed times drag and excludes propeller and electrical losses. Two angles leave polar curvature uncertain. The local 8° result compares forces at exactly the same incidence. local_sensitivity.csv uses the four measured secant slopes dD/dL from the A07 and R50 main grids to estimate ΔD − slope × ΔL. This correction is a sensitivity check. A second angle on each local grid would be needed for an independent bracket.

balance.csv is an idealised moment sensitivity calculation. It adds a point force perpendicular to the free stream at (775, 0, −18) mm, balancing vertical force and moment for three reference heights. It omits elevator drag, thrust moments and changes in the tail flow. The true centre of gravity and trimmed drag remain unknown. No stability, endurance or actuator authority conclusion follows.

pressure_regions.csv integrates the last cell pressure on the wall triangles, mirrored to full span and rotated to wind axes. The root region uses the refinement box. Aft is x > 730 mm. Outer is y > 290 mm ahead of that plane. Inner_other is the remaining region. These cuts are arbitrary. The remaining drag includes shear and the difference between the final snapshot and the force window. pressure_matched.csv interpolates these contributions at the comparison load. The viewer colours are point-interpolated kinematic pressure divided by 98 m²/s², clipped to a common range.

## Reproducing the results

Extract the archive and run `bash run_analysis` from its directory with NumPy, SciPy, VTK and Matplotlib installed. It regenerates the tables, figures and offline viewer. The package includes input surfaces, force histories, wall pressure snapshots, checks and analysis scripts. The volume fields and volume meshes are omitted. testview.py optionally tests the page using Playwright and Chromium.

To solve again, create a clean working directory with the scripts, env and STL inputs only. Edit the local v1912 paths in env, solve, surface and wall as needed. For each of A07 and R50 run `bash dual NAME 8`, `bash dual NAME 10` and `bash rootcase NAME`. A06 and H60 use the dual script with the end time and surface export time changed to 320 and the volume write interval to 160. Each mesh must pass checkMesh. Confirm the force windows before interpreting results. The included A07 and R50 STLs are the exact inputs. Optionally rebuild those with `python body.py A07` and `python body.py R50` using the adjacent A07/mesh.json model, pod.json and VTK 9.6. The STL decimation and geometry rasterisation can be version sensitive.
