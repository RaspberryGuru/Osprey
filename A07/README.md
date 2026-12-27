# Osprey A07 · M5.4 and M5.5 recovery snapshot

**Decision — hold the design search.** The cambered 2° candidate approached the comparison load. Drag and pitch still depend on the mesh. No flight or wind-tunnel validation was available.

These are selected completed results transcribed from recorded solver and analysis output. Values have been rounded. The original workspace became unavailable during the study. This snapshot excludes raw meshes, volume fields, restart checkpoints, original STEP and HTML exports and incomplete runs. All reconstructed code in this directory is provided for recovery and has not been rerun from this snapshot.

## Cruise screening

| Fuselage angle | Configuration | Grid | Lift, N | Drag, N | Pitch coefficient |
|---:|---|---|---:|---:|---:|
| 0° | A07 | N6 | 5.39 | 6.11 | +0.0182 |
| 1° | A07 | N6 | 9.50 | 6.13 | +0.0224 |
| 2° | A07 | N6 | 13.60 | 6.23 | +0.0259 |
| 8° | A07 | N6 | 37.50 | 8.51 | +0.0268 |
| 2° | Cambered pair | N6 | 37.48 | 8.24 | −0.0005 |
| 2° | Cambered pair | N8 | 36.29 | 7.33 | +0.0229 |
| 2° | Cambered pair | N10 | 36.94 | 7.01 | −0.0110 |

The comparison load is 37.33 N at 14 m/s. For the cambered pair, the last two grids differ by about 1.8% in lift, 4.4% in drag and 0.034 in pitch coefficient. The latter two exceed the screening limits. The study cannot establish a drag saving at matched lift and trim.

The cambered pair uses 5.99° additional wing incidence, 2.5% of nominal chord in additional camber and 3.42° additional inboard stabilizer incidence. It is a deformed CFD geometry. Local hardware also deforms. The 2° angle refers to the fuselage reference line. Structural interfaces, actual CG, operating rotors and control settings remain unresolved.

## Data index

- [M5.4 steady trials](M54/steady.csv) include three grades of the native CAD surface, the pressure-adapted mesh, the raster control, two domain checks and two linear-upwind sensitivity runs. The stretched box (far6) held the near mesh fixed. The larger remeshed box (wide6) changed the wall fit.
- [M5.4 pressure breakdown](M54/pressure.csv) gives final-frame mirrored pressure contributions in wind axes. Coordinates are millimetres. Cuts overlap and should not be summed. A positive net value is upward. The tail produced upward force overall even though the rear lift hardware and the elevator edge gave local downforce.
- [M5.5 steady cases](M55/steady.csv) pair final 20-iteration means with final-frame pressure components. The pressure columns separate faces by gauge pressure sign and include both upward and downward contributions. Their sum excludes shear. The pressure split depends on the reference pressure.
- [M5.5 mesh checks](M55/mesh.csv) include the additional geometry warnings. Standard checkMesh passed on these meshes. The extended checks flagged concavity and small determinants. M5.4 and M5.5 grids with the same N have different local refinement.
- [Time-step comparisons](M55/transients.csv) use one physical second and every sample in (0.6, 1.0] s. The three legacy-grid runs passed successive load checks. Even the 0.5 ms run reached peak Courant number 12.88. A single flow6 result cannot establish time convergence on the rebuilt mesh.

## Conditions and checks

OpenFOAM v1912, double precision, incompressible k–ω SST, no-slip walls and wall functions. Rigid half-domain, y = 0 symmetry, 14 m/s, density 1.204 kg/m³ and kinematic viscosity 1.51 × 10⁻⁵ m²/s. Full area 0.405 m², half-model reference 0.2025 m² and reference chord 0.226815 m. Multiply the force coefficients by 47.78676 N for the full-span result. Pitch is about +y at (79, 0, −52) mm in the aerodynamic frame. The CAD frame was shifted upward 60 mm. Belly camera at 45°, stationary rear lift propeller, no front propellers or powered flow.

A steady window compares consecutive 20-iteration means. Limits are 1% in drag and lift, 0.002 absolute pitch coefficient change and 0.0001 final local continuity. Transient windows use 0.2 s each and include sampling checks. A window pass establishes only short-term repeatability. Between refinements require less than 2% drag, 3% lift and 0.01 absolute pitch change. Keep solver changes separate from mesh comparisons. Verify a baseline and a known perturbation before using GPU predictions for selection.
