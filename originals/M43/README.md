# Osprey M4.3 | H-tail cruise screening

Use forces.csv for the eight direct solver runs, matched.csv for the 37.33 N comparison, and rescreen.csv for the next geometry sweep. Negative deltas mean less drag than Round. Read the stability flags before comparing small differences.

## Geometry and methods

Round is the archived M4.2 rounded airframe. Pod switches from 206 to 184 mm width, section power 4 to 3 and nose/aft lengths 137/167 to 220/250 mm. Wing rotates wing vertices about x=65 mm and z=0 with washout increasing linearly to 2° at each tip. Both combines these edits. Twisting the existing loft stations approximates a continuous twist. The outer shapes use the A04 belly camera, 45° tilt and H-tail. All share fixed skid supports, motor and tail geometry. The aerodynamic shell omits service hardware, forward blades, pitot, GNSS and propwash. The rear rotor is stationary. Recheck spar, skid, lid, docking and latch interfaces before detailed design.

OpenFOAM v1912, simpleFoam steady SST, first-order upwind momentum, nominal pre-layer spacing 9.375 mm, four prism layers requested. This is a coarser screen than M4.2. The initial Round mesh failed skew checks and was replaced with a stricter 3.8 skew limit. The other three passed with default limits. No failed mesh contributed loads. Half-domain symmetry, 14 m/s, density 1.204 kg/m³, kinematic viscosity 1.51e−5 m²/s. Forces use 0.405 m² full reference area. Pitch coefficient uses 226.815 mm and the fixed (79,0,−52) mm reference. No elevator adjustment or CG update.

Each angle starts independently on the same mesh for its geometry. Average the last 20 of 200 iterations. Compare with the preceding 20. A pass requires less than 1% lift and drag drift, absolute pitch coefficient drift below 0.002 and final local continuity below 1e−4. Short-term stability does not establish grid independence.

## Refinement

For each shape, interpolate angle, drag and pitch linearly between 7° and 11° at weight. The previous window uses its own lift interpolation. This assumes local linearity, with no stall or trim correction. A large pitch coefficient implies further trim work.

The new screen interpolates within the tested geometry range. It recomputes lifting-line and pod drag, then adds the bilinear interpolation of the four CFD-minus-heuristic **changes relative to Round**. The cross term allows pod and washout effects to interact. The original estimate, last-window correction and previous-window correction are three sensitivity scenarios. Sorting by the largest delta favours changes that help across scenarios. This is neither a confidence interval nor independent validation. The four corner corrections reproduce their training points by construction. Incidence guesses include the corresponding angular residual. If any endpoint fails the window checks, treat the output as a list of experiments only. No endurance estimate or optimization stopping decision follows from this mesh.

## Reproduction

Use Python 3.11+, NumPy 2, SciPy and Matplotlib. From M43 run `python audit.py`, `python refine.py`, and `python plot.py`. The bundled pressure-independent force histories and logs suffice. Inputs include the original Screen polars and equipment boxes. Leave screen.py as an imported library to preserve the archived shortlist.

For new CFD runs copy the scripts and four metre-scale STL inputs to a clean folder, adjust env and solve for local OpenFOAM paths, and run `bash run Round` then repeat for Pod, Wing and Both. To recreate the original three meshes with default limits, remove the maxBoundarySkewness and maxInternalSkewness overrides in case.py for those three only. To regenerate surfaces use Python VTK with body.py and the case name. The archive omits volume fields and polyMesh.

## Decision after the sweep

Only Round and Wing at 7° passed. No angle pair passed. At equal lift the Pod and Wing changes individually increase interpolated drag by 0.083 and 0.058 N. Together they reduce it by 0.037 N, compared with 0.125 N in the previous window. The apparent interaction of −0.178 N is a hypothesis and may reflect mesh or iteration effects. Keep Round as control. The maximum spread across all four is below 1% of Round drag.

The 99-point rescreen keeps Both first across the conservative score. The leading new point (186.2 mm wide, 2° washout) is almost identical to Both. A more informative independent check would be the midpoint at 195 mm width, 162 mm height, exponent 3.5, 178.5/208.5 mm tapers and 1° washout. Its corrected delta changes sign between windows. Start near 8.91°, then solve lift and trim directly. Prioritize resolving force drift and testing mesh sensitivity on Round and Both before spending compute ranking close neighbours.
