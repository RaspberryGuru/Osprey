# Osprey A01 | M2 and M3 concept review

**Review decision** — Keep A01 as the reference geometry and C as the challenger. Resolve lateral stability and verify package sizes before freezing the design. No CFD or FEA has run. No configuration has passed flight acceptance.

![A01](Perspective.png)

Open viewer.html in a WebGL browser. Select Inside to expose spars and electronics, Payload for a close-up, and individual parts for bounding dimensions. The STEP assembly uses millimetres. The propellers are clearance proxies in cruise position. The nose carries the pitot.

## M2 · What changed the choice

All eight architectures use the same analytical wing and equivalent tail effectiveness. This isolates the assumed mass and drag changes. The table uses 14 m/s and the 475 mm motor station. Power is electrical propulsion alone. Negative rear load requires an unavailable downward force in the assumed upright hover.

| Layout | Wing pair | Rear | Tail | Mass kg | Rear share | Static margin | Straight W |
|---|---|---|---|---:|---:|---:|---:|
| A | tractor | lift | twin fins | 3.447 | 30.0% | 12.0% | 71.4 |
| B | tractor | lift | inverted V | 3.432 | 29.5% | 13.4% | 71.4 |
| C | tractor | tilt | twin fins | 3.512 | 31.3% | 8.3% | 68.1 |
| D | tractor | tilt | inverted V | 3.497 | 30.8% | 9.6% | 68.1 |
| E–H | pusher | either | either | 3.432–3.512 | −77% to −72% | negative | excluded |

- **Front pair.** The fixed pusher pivots at x = 300 mm and aft station at 530 mm bracket none of the modeled CGs. Moving motors outboard to 605 or 740 mm leaves the pitch balance unchanged. For equal vertical loads the wing pair needs x = (3 CG − 530)/2, around −153 mm for A. A translating mount or different hover arrangement needs a separate study. Outboard placement increases the vertical thrust bending lever by 56% from 475 to 740 mm with no modeled efficiency gain. No pusher wake benefit or penalty was assumed.
- **Rear tilt.** A 65 g tilt allowance and assumed reduction in equivalent drag area from 0.002 to 0.0005 m² buy C about 3.3 W. That gain depends on the stopped propeller and thrust sharing. Losing just over three percentage points of net cruise efficiency would erase most of it. Keep A for fewer moving parts while that gain remains uncertain.
- **Tail.** A uses a 630 × 100 mm horizontal surface and two 141 × 150 mm fin envelopes. Matching 0.063 m² effective horizontal and 0.0423 m² vertical area by cosine-squared and sine-squared projection gives an inverted V about 39° above horizontal and 258 mm high at the apex. The 15 g servo credit is provisional. A shared rudder linkage could remove that advantage. Equal pitch and yaw commands of 35% each would demand 70% on one mixed surface under simple sum/difference mixing, exceeding the 60% routine target. Actual hinge moments and simultaneous demands are unknown.

### Wing search

NeuralFoil small generated 2,025 section samples at Ncrit 5 from Re 130k to 330k. These are surrogate predictions. The model interpolates pre-peak lift polars at mean chord and estimates tail force from section moment and CG. Drag includes section drag, 0.004 roughness allowance, finite-span and tail induced terms, 0.011 m² lumped parasite area plus rear rotor allowance. Assume 67% net efficiency. Profile drag uses total lift coefficient before the trim correction. Thrust-line moments, local interference and propwash are omitted.

SLSQP used three deterministic starts per foil on layout A. Bounds were 1.65–1.80 m span, 0.36–0.45 m² area, 0.60–0.85 taper and 13–19 m/s. Constraints were a 170 mm tip minimum, 8–15% estimated static margin and wing CL ≤ 0.95 at 30° bank. All 15 runs returned solver success. These are screening constraints, with no measured stall speed.

| Section | Thickness | First converged power at 13 m/s |
|---|---:|---:|
| E205 | 10.5% | 64.0 W |
| MH32 | 8.7% | 64.2 W |
| SD7037 | 9.2% | 64.3 W |
| NACA 2412 | 12.0% | 64.7 W |
| NACA 4412 | 12.0% | 65.3 W |

The speed and span limits bind. The lowest power is conditional on those bounds. Choose 2412 for spar depth and lower pitching moment than 4412. Round the planform to 260/190 mm chords, straight quarter chord, 0.405 m² area, AR 8 and 226.8 mm MAC. At 14 m/s the model gives Re 210k, L/D 9.90 and tail force −0.30 N. This review speed gives more turn margin than 13 m/s.

Symmetric lifting-line runs at 12 and 24 terms compare 0°, −1° and −2° washout. At 14 m/s and 30° bank the outer fifth reaches local CL 0.754 untwisted versus 0.708 with −2°. A01 retains zero twist as the comparison datum. Keep −2° for stall evaluation. The linear model cannot predict stall sequence.

### Energy and stability

The level reference circuit uses two 200 m straights and two 40 m radius semicircles in calm air. At 14 m/s the bank is 26.5°. Mean propulsion is 73.9 W. With M1 assumptions of 40 W continuous nonpropulsive load, 400 W vertical for 2 min and 300 W transition for 1 min, 60 minutes consumes 128.6 Wh of 153.5 Wh available after reserve and ground use. At 50% propulsion efficiency only 1.1 Wh remains. At 17 m/s even the nominal case misses by 5.3 Wh. Peak current, climb, VLOS boundary and wind performance remain open.

The neutral point estimate uses 90% tail dynamic pressure, 0.75 lift slope ratio, 0.38 downwash gradient and a 4% MAC fuselage penalty. Changing downwash gradient from 0.25 to 0.50 and pack location by ±20 mm spans 5.6–18.7% static margin. This is sensitivity only. The aft pack shift would conflict with the Pi tray in the current model.

**Lateral stability remains open.** Two decoupled four-state models use assumed derivatives in aero.py and lumped inertia. At nominal CG the example longitudinal damping ratios are 0.60 and 0.048. The lateral matrix has a positive spiral root from +0.018 to +0.270 per second across the tested roll derivatives. These numbers describe the assumed matrices. Derive geometry-specific derivatives and compare dihedral and fin area before relying on the modes. No actuator saturation, transition controllability, hover yaw or automatic recovery claim is justified.

## M3 · Packaging and clearance

![Payload envelopes](Payload.png)

Datum is root leading edge, x aft, y spanwise, z up. Estimated CG is (75, 0, −40) mm. The nominal 8–15% band corresponds to x 68–84 mm. Components.csv (lowercase filename) includes the 940 g pack, 160 g FPGA allowance, 80 g backup and 130 g miscellaneous allowance. Inertia is a point-mass estimate in kg m². Component centres are mass allowances and can differ from CAD envelope centres.

Nine rounded equipment envelopes clear each other and lie inside the outer pod solid by CAD intersection volume. Pack 188 × 80 × 80 mm, Pi 88 × 62 × 35 mm and KU5P 164 × 116 × 48 mm are placeholders. Only 7 mm separates the nominal pack and Pi along x. Check real dimensions, shell, wiring, cooling, camera sightline and mounting before freezing the pod. The 61-part STEP round-trips through OpenCascade. Skin, spars, fittings and internal equipment intentionally overlap in this envelope assembly. Control outlines, flat tail surfaces and props are schematic. It is unsuitable for direct fabrication or flow meshing.

The 254 mm forward disks rotate on a 110 mm offset from pivots at (−120, ±475, 30) mm. Sweep.csv samples 0–90° at 1° intervals using conservative separating planes. Minimum lateral gap to the boom socket bound is 20 mm. Minimum disk-to-level-ground clearance is 90 mm using skid datum −187 mm. The aft disk spans x 403–657 mm, leaving 28 mm to the pod end and 88 mm to the fin leading edges. Rear motor and hub interfaces are excluded. Disk thickness, blade flex, deflection, harnesses and landing attitude still require a tolerance study. Only A01 received this sweep.

## Reproduce

Use Python 3.12 with cadquery 2.8.0, aerosandbox 4.5.0, neuralfoil 0.4.3, NumPy and SciPy. From this directory run python aero.py then python model.py. The optional render.py uses Playwright and Chromium for screenshots. The viewer embeds Three.js r150.1. The CAD script sets geometry in mm and the aero script uses SI. Synchronize edits to the rounded baseline manually. The mass table is shared through mass.py.

- polars.csv, history.csv and best.csv record section predictions, optimizer callbacks and endpoints.
- layouts.csv contains all 144 layout, station and speed cases. Its hover flag checks positive rear force only.
- span.csv, modes.csv, circuits.csv and sweep.csv contain the sensitivity studies.
- components.csv and inertia.csv document the mass model.

The next review should resolve measured package dimensions, propulsion maps, lateral derivatives and control authority. CFD is on hold for owner review.
