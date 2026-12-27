# Osprey M4.4 | H-tail convergence audit

**Decision — keep both finalists.** Do not count any small design gains toward the two-iteration stopping condition until the grid and force checks are met. The previous 0.29% advantage was an untrimmed interpolation from incomplete runs. It should not be used to select a design.

## Run register

Round is the M4.2 rounded control, 206 mm wide with a fourth-power superellipse, 137 and 167 mm end tapers and no twist. Both uses a 184 mm wide third-power section, 220 and 250 mm tapers and 2° washout. Mid uses 195 mm, power 3.5, 178.5 and 208.5 mm tapers and 1° washout. All have 162 mm pod height, 1.8 m span and the same H-tail. Linear is Round with higher-order momentum transport.

OpenFOAM v1912 steady incompressible SST at 14 m/s. Air density 1.204 kg/m³, kinematic viscosity 1.51e−5 m²/s, mirrored half-domain, reference area 0.405 m². Pitch moment is about +y at (79, 0, −52) mm with 226.815 mm reference chord. Only the positive half is resolved. Rear prop parked, forward blades and powered wake excluded. The simplified shell omits service openings, internal cooling flow and small equipment. No crosswind or time-resolved simulation. STL files are CFD inputs in metres.

- At 7° and 11° the two finalists continue from M4.3 iteration 200 to 440. These restarts retain the original mesh and numerics.
- At 9° the finalists run on three grids with nominal pre-layer surface sizes of 11.72, 9.38 and 7.81 mm. Grid labels 8, 10, 12 denote background subdivisions, increasing with resolution. The same domain and five surface refinement levels are used. Four prism layers requested. The medium meshes are reused. Mid runs on a new medium mesh. The two fine cases extend from 320 to 560 after failing pitch drift at 320.
- Linear starts from the control at iteration 320 and continues to 560 using linear upwind for velocity and reduced pressure and velocity relaxation. Differences include the relaxation change if convergence is incomplete. It is a separate sensitivity check.
- forces.csv uses the last 20 iterations. initial.csv preserves the fine cases before extension. Compare against the preceding 20 for relative drag and lift change below 1%, absolute pitch coefficient change below 0.002 and final local continuity below 0.0001. Older means use iterations 100 to 61 from the end. A pass measures short-term drift only. Mesh changes use the finer result as denominator. gates.csv tests stability and the medium-to-fine drag threshold. These are necessary conditions. A pass alone does not certify accuracy. See wall.log files for wall resolution extremes.

## Trim and design search

On the medium mesh Mid lifts 38.46 N at 9°. It fails to establish the predicted equal-lift drag because the target was 37.33 N. A single incidence cannot determine its lift slope. Do not train an equal-lift correction from this point.

trim.csv uses piecewise linear interpolation of the 7°, 9° and 11° medium results. It solves lift balance with an incremental lift at the horizontal tail quarter chord. The moment arm projects the 696 mm longitudinal and 34 mm vertical offsets perpendicular to lift. A negative value means added downward force. Drag in this table is the unchanged airframe drag at the estimated incidence, excluding elevator and trim drag. This does not demonstrate the 30% cruise actuator utilization limit.

Separately, search.py solves a lifting-line approximation with section moments from the M4.2 XFOIL tables, simplified tail induced drag, assumed tail profile coefficient 0.014 and efficiency 0.8. Wing lift plus tail lift equals 37.33 N. The reduced pitch equation neglects vertical offsets, drag moments, fuselage and propulsion moments. Its small nominal required tail load conflicts with the whole-airframe correction. Those quantities model different loads and should not be equated. Use the reduced model only to generate candidates.

SLSQP varies pod fraction from 0 (Round) to 1 (Both pod) and washout independently from 0 to 2°. It enforces the 12 mm internal equipment envelope check. Three deterministic starts at 12, 24 and 48 harmonics reach the narrowest pod and largest twist bounds. See trace.csv for every objective call, search.csv for endpoints and cg.csv for ±10 mm CG scenarios. These runs minimize partial drag at fixed speed, not measured battery power. No mesh-sensitive CFD deltas were fitted as ground truth.

## Reproduction

With Python 3.11+, NumPy 2, SciPy and Matplotlib, run python assess.py, python gates.py, python search.py and python plots.py from M44. The source package includes solver dictionaries, coefficient histories, solver and wall logs, polars, geometry and scripts. It omits volume fields and polyMesh. For CFD regeneration adjust env, solve and wall to the OpenFOAM installation. restart and grid reference the M4.3 sibling meshes and checkpoints. Rebuild them from the previous package if needed. batch launches 9° cases, extend continues each fine case, and higher runs the alternate scheme by grid number. Use fresh output directories. Mid regeneration needs VTK and the included A04 mesh input.

## Two further refinements and the tail check

After 11.72, 9.38 and 7.81 mm, we ran both finalists at 6.70 and 5.86 mm using finer (grid 14 and 16). The five-grid first-order test is distinct from the three-grid higher-order diagnostic. Run edges.py to check the open STL boundaries. All open edges are at y below −40 mm, outside the CFD domain. There are no nonmanifold edges in the source surfaces.

tailarea.py measures the central 580 mm of horizontal tail from the solver boundary triangles. It estimates projected area from half the absolute vertical area sum and compares against 0.029 m² per half. Values slightly over 100% reflect face slopes, discretization and the rectangular selection. The vertical pressure resultant sums kinematic pressure times the vertical component of outward fluid area, times density and symmetry factor. It is a snapshot, not an averaged force. It excludes shear and the outboard 25 mm on each side. At grid 12 the last written field is iteration 480, versus 560 for the coefficient history. For restarts ending off a write interval, near-wall statistics likewise use the last written field. Run tailarea.py using VTK to regenerate tail.csv. The central tail pressure changes substantially even where projected area is close. Do not infer that tail loading alone accounts for all drift.

The geometry includes a blunt 9 mm stabilizer and 8 mm elevator. A 5.86 mm cell spacing before layers is still only 1.4–1.5 cells across this thickness. The layer stack resolves part of the fluid boundary layer, not additional geometric detail inside a solid. Prioritize a body-fitted airfoil and tail mesh with controlled leading and trailing edges and a resolved wake. Reassess unsteadiness with physical time stepping, three time steps and time-averaged loads if the separated flow does not settle. A steady iteration history is not a time signal.

Run gates.py after assess.py to check the finest pair of each series. For regeneration run bash finer Round 14, bash finer Round 16 and the same commands for Both. Use bash surfaces to export the pressure patches once all cases exist. The optional shell scripts reference the original unpacked v1912 installation paths.

Grid 16 on both designs was subsequently extended from 320 to 480 using bash settle with the case directory name. Export these final fields with bash surface extended/RoundNine16 480 and the corresponding Both case before running tailarea.py. The analysis selects these extended runs in preference to the earlier 320 snapshots. initial.csv retains the unextended 320 results on grids 12 and 16. The 480 snapshots on grid 16 correspond to the end of the coefficient history. Use python summary.py to regenerate RESULTS.md.
