# Osprey A03 | Ground-removable avionics pod

Open A03.html offline in a WebGL browser. Choose Detached to see the closed unit below the airframe, Pod for the exterior, Top access for bench service and Dock for the split interface. Skeleton hides the wing skins and hull. Lift upper trays hides the Pi and emergency battery together for inspection. Wiring shows paths inside the open pod. Select a run to isolate it. Use Skeleton with Harness enabled for the entire aircraft. Switch tails at any time.

## Mechanical boundary

The pod carries both batteries, converter, distribution and emergency changeover allowances, flight controller, receiver, airspeed sensor, pitot, camera, compute and skids. Both wings, drives, GNSS, tail and saddle stay on the airframe. The four lateral pins are manual ground-maintenance hardware. There is no in-flight release. Two split connector envelopes under the saddle represent a power group and a separate signal group. These require actual polarization, contact protection, alignment and current ratings before detail design.

Support both halves and isolate energy before uncoupling. Withdraw the four pins sideways, lower the closed pod vertically to separate the interfaces and rest the pod upright on its skids. Six orange catches indicate the separately retained top cover. Leave the connector blocks with the pod as the cover lifts. Remove the upper battery bridge before lifting the main battery and the Pi bridge before lifting the FPGA. The recessed camera sits beneath the edge of the changeover module. Remove that module for access if necessary. A ledge, load-bearing latch details, protected isolation access, captive pin keepers and connector mounting brackets remain to be designed. Do not treat release, retention or reattachment as physically verified.

The CAD generator checks selected solid interferences at six offsets from installed through 200 mm down with pins removed. Nominal clearance at the lug to cheek interface is only 0.5 mm. Check tolerances and elastic deformation before fabrication. STEP files use solid envelopes with intentional fitting overlaps. The lens projects 6 mm below the belly and has 11 mm of static clearance to the skid plane. A recessed window or guard warrants consideration for belly landings.

## Balance and access

Coordinates in mm are aft from root leading edge, right from centreline and up. A common estimated budget of 3.732 kg includes 78 g for the dock, 83 g for trays and 125 g for wiring. This adds 141 g versus A02. Equal 135 g tail allowances isolate the layout change. Harness mass has yet to be derived from gauges and connectors.

| Tail | CG x,y,z (mm) | FC envelope centre to CG | GNSS lead on airframe |
|---|---|---:|---:|
| H | 79.4, −1.6, −52.2 | 12.2 mm | 1,119 mm |
| Inverted V | 79.5, −0.2, −48.9 | 15.1 mm | 1,383 mm |

Both batteries and the FC are centred laterally. A lateral mass offset affects trim. An accelerometer away from the CG sees angular acceleration and centripetal terms during rotation. Determine the actual IMU location on the PCB before applying a lever-arm correction. The 10 mm gap between battery bodies and 24.5 mm between computing envelopes include carrier space. Cooling and restraint clearances remain open.

## Harness assessment

The viewer draws 3D bundle centrelines with assumed diameters, using the waypoints in routes.csv. STEP solids omit wiring. Individual route totals include shared corridors and one 87 mm pressure-tube route. They count neither individual conductors nor a purchasable loom length. The CSV adds 15% as a provisional slack allowance. Units are mm. In the viewer red represents propulsion and battery leads, gold regulated power, blue signals, green sensors and purple CSI. No Pi or FPGA data connection to the FC is included. Compute power and camera capture remain connected.

| Scope | Route sum |
|---|---:|
| Pod, 15 paths | 3.360 m |
| Common airframe | 4.837 m |
| Inverted V additions | 2.923 m |
| H additions | 2.662 m |

The highest service congestion is around the starboard converter exits and distribution area. The long Pi and FPGA feeds are 637 and 508 mm. Check round-trip voltage drop, inrush and ripple at workload peaks. The camera ribbon centreline is 326 mm. Verify connector orientation, bend radius and link integrity before ordering. Route all returns alongside their outgoing supply conductors. Keep the receiver antenna clear of carbon and high-current paths. Only the antenna feed endpoint is represented.

The script samples pod centrelines against eight equipment boxes and checks bundle pairs at roughly 1 mm spacing. The final run found no centreline inside those boxes and no pair with less than 3 mm nominal jacket clearance. The sample excludes mounts, connector backshells, airframe runs, physical ribbon width, strain relief, service loops and vibration. It cannot establish signal integrity or routability of the finished harness. No electrical simulation was performed. Test GNSS, compass bus timing, ELRS link quality and servo activity under load. Ferrites require frequency and current characterization. They cannot remove a static magnetic bias or correct excessive bus capacitance.

## Tail decision

The V rises 258 mm over each 315 mm half-span, about 39.3 degrees from horizontal. With 122 mm chord and 407 mm panel length, simple squared projections yield about 0.0595 m² horizontal and 0.0399 m² vertical, roughly 5–6% below the A01 analytical H targets. For matched first-order areas test about 129 mm chord next. The H comparator retains simplified A02 surfaces. Neither projection establishes aerodynamic equivalence. The V gives two mixed surfaces and a central GNSS site, but combined pitch and yaw can use up control travel and GNSS wiring is longer. Keep both candidates through the authority review. No new aerodynamic, structural or flight claims are made.

## Reproduction

Python 3.12, CadQuery 2.8.0, NumPy and SciPy. Run python mass.py, python model.py and python viewer.py here. The last command runs harness.py and embeds the local Three.js distribution and meshes. Optional render.py uses Playwright and Chromium. components.csv covers H, V_components.csv covers inverted V. The included viewer and STEP files can be used independently.
