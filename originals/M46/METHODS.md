# M4.6 | Methods and limitations

## Comparison

The A05 high wing and A06 integrated wing are compared at the same 37.33 N reference load, using the same 14 m/s free stream. Weight has not been recalculated for the new geometry. These are fixed-elevator results, not trimmed flight. The 60 mm drop in A06 also moves motors, booms and tail relative to the pod and changes how the roots meet the fuselage.

H60 is an aerodynamic control. It uses A05's external wing and root surfaces, bringing the pod, skids and belly camera 60 mm higher relative to the flight module and merging the overlap. This is equivalent to lowering the flight module relative to the pod. Portions of the old roots disappear inside the new union. It has no verified spar paths, open-bay interface, internal clearance or buildable attachment scheme. It isolates the relative-height change more closely than A05 versus A06 alone. It does not isolate the main wing independently of the motors and tail.

The wing coordinates are aligned across the three runs to reduce grid alignment differences at the tail. The moment reference is (79,0,−52) mm in this common frame, mean aerodynamic chord 226.815 mm. A06 and H60 are 60 mm higher at the pod than A05 in this frame. Positive pitch moment is about +y. moments.csv demonstrates the effect of shifting the reference vertically. The actual CG is unknown. balance.csv estimates incremental tail lift for a point force at (775,0,−18) mm to close the pitch and vertical load equations under reference shifts of 0, 30 and 60 mm. This is a sensitivity test. It excludes elevator and trim drag and cannot establish trim authority.

## Solver

OpenFOAM v1912 simpleFoam, incompressible steady SST, first-order upwind, density 1.204 kg/m³ and kinematic viscosity 1.51e−5 m²/s. Mirrored starboard half, full reference 0.405 m². Mesh settings inherit M4.5, with a local horizontal-tail box, approach region and wake. Grids 8 and 10 have nominal tail cells of 2.93 and 2.34 mm respectively. Other body cells are four times larger before prism layers. Each incidence starts independently. Within each grid and shape all incidences use the same mesh.

Closed solid inputs use the CAD tessellations plus the common solid pod loft to seal service seams. They were rasterised on a 1.6 mm grid, smoothed and decimated. All three passed surfaceCheck for closure and illegal triangles. The negative-y extension lies outside the computational half-domain. Belly camera tilted 45°. The forward propeller blades and hubs, GNSS and internal boards are omitted. The rear propeller is stationary. No powered wake, transition, sidewind, cooling flow or surface roughness.

The mean of the last 20 SIMPLE iterations was compared with the preceding 20. Pass limits are relative lift and drag change below 1%, absolute pitch coefficient change below 0.002 and last local continuity below 0.0001. These windows cannot establish mesh independence. See forces.csv and solver histories. The earlier M4.5 cases had different airframes. Their loads are not mixed into this comparison.

## Reading the data

matched.csv linearly interpolates drag, pitch coefficient and incidence in lift between the 6° and 9° points bracketing the target. The 11° coarse point tests interpolation sensitivity over a wider bracket. older_drag uses the earlier 40-iteration window ending 60 iterations before the final step. sensitivity.csv uses the coarse 6°–11° secant slope at both grids as a separate diagnostic. Pressure contributions in pressure_regions.csv use the last wall pressure snapshot integrated over triangulated solver faces, reflected and projected to wind axes. Centre includes everything ahead of x = 730 mm within 290 mm of the centreline. Outer covers the remaining span ahead of that plane. Aft covers all faces behind the plane. The residual includes shear and snapshot-versus-window differences. Individual region forces depend on the chosen boundaries. The viewer colours show point-interpolated kinematic pressure divided by 98 m²/s² with a common clipped range.

## Reproduction

From M46, use Python with NumPy, SciPy, Matplotlib and VTK. Run audit.py, compare.py, regions.py, graph.py, inspect_mesh.py and buildview.py. Solver histories and wall fields are included. The separate viewer embeds Three.js. For a fresh solve copy the scripts and three STL inputs to a clean folder, set env, solve, wall and surface for the installed OpenFOAM distribution. For each of A05, A06 and H60 run bash pair NAME 8 then bash middle NAME 8 then bash middle NAME 10 then bash low NAME. Check all logs. The package omits volume fields and polyMesh. The optional solid.py uses CadQuery 2.8 to rebuild pod.json. Then body.py NAME rebuilds each STL.
