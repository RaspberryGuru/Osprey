# M4.1 | Method, scope and limitations

The job asks which A03 or A04 geometry deserves further testing. Steady, incompressible 3D Reynolds-averaged Navier–Stokes runs used OpenFOAM simpleFoam v1912, SIMPLE pressure coupling and k–ω SST with wall functions. The comparisons are numerical screening. They do not qualify the aircraft or establish its endurance.

### Matrix

A is the A03 fixed recessed camera. B and N are the A04 belly and nose installations at 45° down. These comparisons include the installation geometry, notably the extended skids on B. H and V denote conventional and inverted-V tails. F is a local A05 fairing experiment derived from B. It retains the A04 mass for a common-lift comparison. No credit for a lighter or heavier tail is assumed. The pressure viewer uses the last saved field of each case. The tables average the final 20 SIMPLE iterations.

### Boundary conditions

- Air at 14 m/s, kinematic viscosity 1.51 × 10⁻⁵ m²/s and density 1.204 kg/m³. Reynolds number about 210,300 at the reference chord. At 6° the flow points aft and upward in body axes. The 8° repeat changes velocity and lift/drag reporting axes together. The settings imply about 1% turbulence intensity with k = 0.0294 m²/s² and ω = 15.65 s⁻¹.
- Domain x = −3…6 m, y = 0…3 m, z = −3…3 m. Fixed freestream on upstream, outer lateral, top and bottom boundaries. Zero gauge pressure and zero velocity gradient downstream. Symmetry at the centre and no slip at the stationary body. The domain size has not been varied. Far-field constraints can influence circulation and wake recovery.
- Reference half area 0.2025 m², chord 0.226815 m. Forces in newtons use the full area, 0.405 m². Pitch is about the common body datum (79, 0, −52) mm, positive about +y, not each configuration's exact CG. Off-centre half-domain roll, yaw and side loads have no full-aircraft interpretation here.
- Aircraft geometry is the positive-y half of rasterized CAD reflected across the centreline. Small details such as pitot tubes, GNSS housings, forward propeller blades and internal hardware are omitted. The aft lift rotor is stationary in its spanwise parked orientation, with thin parts poorly resolved. The rear propeller, booms and mounts use the concept envelopes. No actuator disks, motor flow, controller response, crosswind, cooling flow, transition model or print roughness. Actual aerodynamic differences can reverse.
- Grid count N specifies the background cell count across 3 m. Four surface refinement levels give nominal minimum sizes 3/(16N) m before snapping. No prism layers. Thin members can lose surface area and disconnected details can be lost. A passing checkMesh checks cell validity, not agreement with the intended shape. The final pressure meshes show the actual discretization. Turbulent wall functions span mixed y+ regimes, under-resolving low-Reynolds-number separation and transition. A first-order upwind momentum scheme also dissipates the wake and can strongly bias drag.
- Linear upwind with cell-limited velocity gradients was tested via restart on B/V, leaving turbulence transport upwind. It serves as a sensitivity test. Failure to stabilize in steady flow calls for better spatial resolution and transient testing. A transient change observed during iteration is not a physical time series.

### Checks

Compare iterations 161–180 and 181–200. Accept a screening plateau only for changes below 1% relative in mean lift and drag, absolute pitch coefficient change below 0.002 and last local continuity error below 0.0001. Review initial residuals, coefficient scatter and bounding messages in the solver logs separately. Meeting plateau checks does not establish mesh convergence. A three-grid spread involving a failed plateau is a diagnostic, not a formal uncertainty bound. Avoid Richardson extrapolation where the solutions are not in an asymptotic regime.

Pressure forces by spatial window in zones.csv use oriented wall triangles and cell pressures at the last saved field. Values double the half-model integral. The fore and aft windows select the central body below z = −30 mm inside y = 110 mm ahead of x = −310 mm and between x = 313 and 515 mm respectively. These are approximate attribution windows, not independent component drag measurements. Skin friction is included in the solver force coefficients but excluded from these window integrals.
