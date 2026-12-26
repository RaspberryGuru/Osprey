# Osprey | System requirements specification

**Revision 0.2 · Draft for owner review · Phase 1, parametric feasibility**

Osprey is a dry-weather, vertical take-off and landing (VTOL) aircraft for testing a KU5P convolutional neural network accelerator in flight over a Québec field. The useful outcome is sustained camera processing with the full computing payload aboard, under independent pilot supervision. Cruise efficiency drives the design once the aircraft can take off, transition, manoeuvre and land with adequate margins.

**Decision requested** — Approve the requirements, comparison method and provisional test conditions below. Approval releases this document to Osprey’s main branch and starts engineering analysis. It selects no airframe and authorizes no purchases or flights.

## 1. What counts as success

The numbered requirements are binding for the study. A target guides selection. A proposed value is a working assumption for comparison that must remain visible in results. Record each finding as **pass**, **fail** or **open**, with evidence and applicable conditions. A simulation pass applies only to the model. Flight performance remains unverified until measured.

| ID | Requirement | Evidence required for the design review |
|---|---|---|
| MIS-01 | Complete at least 60 airborne minutes on one existing 6S 10 Ah Li-ion pack, including vertical departure, both transitions and vertical landing. Carry the complete payload throughout. | Time history of power, voltage, current, energy and reserve for the reference mission in §2. Report additional endurance up to the 120-minute stretch goal. |
| MIS-02 | Support dry-weather operation in winds through 30 km/h (8.33 m/s), including headwind, sidewind and gust exposure. | Phase-by-phase wind envelope, return capability, energy and limiting case. Identify any unverified phase. |
| GEO-01 | Limit deployed wing span to 1,800 mm including fixed tips and winglets. | Dimensioned projection. Report overall rotor envelope separately, including any overhang beyond the wing. |
| GEO-02 | Provide vertical take-off and landing without a runway and sustained wing-borne cruise. | Force and moment balance from hover through cruise and back, including landing at low battery voltage. |
| PAY-01 | House the battery, flight controller, Pi 5, KU5P board and ordinary Pi camera with mounting, cabling, cooling and optical access. | Parametric packaging model, interference report, mass and centre-of-gravity range. |
| PAY-02 | Operate the camera, Pi and FPGA together throughout the cruise test. Preserve flight-critical power and pilot command if companion computing resets or overloads. | Workload definition, power and thermal budgets, fault analysis and proposed isolation checks. |
| COM-01 | Preserve pilot command within visual line of sight (VLOS) using the existing RadioMaster Pocket 2.4 GHz ExpressLRS transmitter. Require no LTE, ground station or companion computer for pilot command. | Receiver compatibility, channel allocation, power path, antenna placement and link-loss review. |
| STR-01 | Use lightweight foaming PLA for the primary printed shell and continuous carbon members for both main and secondary wing spars. | Material map and load paths through wing, spar joints, mounts and tail. |
| DYN-01 | Maintain stable trimmed wing-borne flight and sufficient actuator authority across the proposed loading and manoeuvre envelope. | Stability derivatives, trim map and actuator margins per §5. |
| COST-01 | Target approximately CAD 500 in incremental build costs. | Itemized totals and lower-cost alternative for any overrun. Treat the amount as a target pending confirmation. |

## 2. Proposed reference mission and wind cases

Use the same mission for every candidate. These conditions make the first comparison reproducible. They can be revised if measured operating data becomes available.

| Phase | Duration | What the energy model must include |
|---|---:|---|
| Vertical departure and climb | 60 s | Lift, climb, avionics and computing |
| Outbound transition | 30 s | Simultaneous rotor and wing loading, tilt actuation and acceleration |
| Wing-borne field circuits | 57 min | Trim, turns, camera capture, inference, logging and cooling |
| Inbound transition | 30 s | Deceleration, lift recovery and actuator loads |
| Hover, descent and touchdown | 60 s | Low-voltage thrust, control margin and landing power |
| **Total** | **60 min** | Count airborne time once. Account separately for ground energy from the same pack. |

- **Reference case** — Dry, calm air, 20 °C and 101.3 kPa. Use repeated closed circuits with equal opposing straight legs and coordinated turns. Publish track dimensions, bank, altitude profile, airspeeds and duty cycle before ranking candidates. Keep the route within a declared VLOS boundary. Use identical ground tracks for wind comparisons.
- **Wind case** — Repeat the mission at intermediate winds and 30 km/h from along-track, cross-track and oblique directions. Calculate heading correction, ground speed, return time and remaining landing energy. Check hover and both transitions in adverse headings. Report maximum sustainable mission duration in each case. The proposed 60-minute threshold applies to the reference case. Wind cases require a feasible return and landing with reserve, allowing shorter flights.
- **Gust case** — Treat 30 km/h as the proposed peak horizontal wind, including gusts. Also screen it as steady wind. Sweep gust rise time and duration and document the starting wind. Assess vertical disturbances separately. Vertical gust amplitude, field elevation and seasonal temperature limits remain open. No rain, icing or all-season qualification is implied.
- **Energy reserve** — Propose retaining 20% of characterized pack energy at touchdown. Define pack energy from a full charge to the permissible loaded cutoff under the applicable temperature and current profile. Include voltage sag, conversion losses and all auxiliary loads. Verify that the pack can still supply landing current. Report sensitivity at 10%, 20% and 30% reserve.
- **Sanity check** — At an assumed 3.6 V nominal per cell, the nameplate estimate is 216 Wh. A 20% reserve leaves 172.8 Wh before ground consumption and capacity derating. For a one-hour mission this corresponds to 172.8 W average across all phases. No pack performance or endurance has been measured here.

## 3. Configuration comparison

**ARC-01** — Start with a high-wing twin-boom tricopter with two tilting wing rotors. Evaluate all eight combinations below or document the physical constraint that eliminates a combination. Retain the same payload and energy assumptions across comparisons. The preferred architecture has at least two tilt rotors. Document any proposed departure and its benefit.

| Variable | Option A | Option B |
|---|---|---|
| Wing-mounted pair | Tilting tractor pair | Tilting pusher pair, including outboard positions near the tips |
| Aft rotor | Dedicated vertical lift, stopped in cruise | Tilting rotor providing pusher thrust in cruise |
| Tail | Horizontal stabilizer and twin fins | Inverted V with two independently driven ruddervators |

**ARC-02** — Vary lateral position independently of tractor or pusher placement where geometry allows. Sweep each propeller disk through the complete tilt range. Include elastic deflection, build tolerances, ground clearance, wiring, booms, tail, control surfaces and neighbouring disks. Record minimum separation and the condition producing it. Reject intersections. Keep uncertain clearances open.

**ARC-03** — Compare aft propulsion options at equal aircraft speed and required net thrust. Include stopped or folded propeller drag, extra tilt mass and power, wake losses, thrust sharing, pitch moments and low-throttle efficiency. Evaluate wingtip mounting penalties in bending, torsion and roll inertia. Assess changes in hover yaw authority and reaction torque.

**ARC-04** — Size both tails for comparable stability and trim requirements. Count actual actuators, linkages and movable surfaces. Test combined pitch and yaw demand against individual ruddervator limits. Account for propeller wake, boom loads and ground clearance. Credit a servo saving only if demonstrated.

## 4. Installed equipment and evidence

| Item | Treatment in the baseline |
|---|---|
| [Existing 6S 10 Ah pack](https://www.aliexpress.com/item/1005009539028293.html) | Retain. Resolve pack variant, size, mass, connector, limits and loaded voltage curve. The owner’s strong thrust observation with 10-inch props is qualitative. Exclude it from calibrated thrust data. |
| [OpenSourceSDRLab KU5P board](https://www.aliexpress.com/item/1005010313273869.html) | Model the complete refurbished Kintex UltraScale+ evaluation board, heatsink, connectors and mounting. Record board revision and operating rails. |
| Raspberry Pi 5, 4 GB and Pi camera | Include cooling, storage and MIPI cable routing. Use Pi CSI as the reference path. Direct FPGA capture requires verified electrical and protocol compatibility. Preserve a clear downward view for possible visual odometry. |
| [H743-WLITE](https://www.aliexpress.com/item/1005009417730633.html), [M10Q-5883](https://www.aliexpress.com/item/1005012397425619.html), [ASPD-4525](https://www.aliexpress.com/item/1005010676316555.html) | Retain flight controller, GNSS/compass and pitot system. Check pin allocation, regulator limits, vibration exposure, magnetic interference and pitot flow quality. |
| [Dogmang 2812 900KV](https://www.aliexpress.com/item/1005011767556090.html), [EMAX BLHeli 40 A](https://www.aliexpress.com/item/1005008292629428.html) | Benchmark existing equipment against alternatives. Check quantities and exact ratings before counting reuse. Allow different aft and wing propulsion. |
| Pocket ELRS and [optional 3DR telemetry](https://www.aliexpress.com/item/1005006415017873.html) | Budget a compatible receiver unless already available. Omit, retain or replace telemetry. Disable ground-station RC overrides. Check Canadian radio requirements before selecting a transmitter variant. |

**DAT-01** — The links identify owner-supplied references. Verify variants against drawings, documentation or measured data. Tag inputs by source, units, applicability and uncertainty. For unavailable dimensions or loads use bounded estimates and disclose ranking sensitivity. Use the present full-size computing stack without weight savings or a multispectral camera allowance.

**DAT-02** — Define representative and peak inference workloads using measured or documented board power, camera rate, FPGA activity, clock and cooling configuration. Before workload data exists, report endurance versus combined computing watts and the maximum allowable continuous load for 60 minutes. Keep the workload-specific result open.

**DAT-03** — Prefer published motor, propeller and ESC performance maps or independent tests matched to voltage, propeller and airspeed. Separate static thrust from forward-flight performance. No owner-built thrust bench is required for this phase. Flag extrapolations and unresolved peak-current or thermal limits.

## 5. Required engineering analyses

| ID | Analysis | Acceptance evidence |
|---|---|---|
| OPT-01 | Explore discrete layouts separately. Sample continuous geometry, refine feasible regions with constrained gradient-based optimisation and use CFD results to update and rerun the search. | Versioned design vectors, bounds, seeds, objective and constraint histories, stopping criteria, repeat starts and rejected cases. Report the best feasible candidates found and sensitivity to assumptions. |
| OPT-02 | Minimize battery power in trimmed wing-borne cruise at equal payload and mission conditions. Use total mission Wh, margins and cost to select among feasible candidates. | Compare at common airspeeds and individually optimized speeds. Report trade-offs if no candidate satisfies all requirements. |
| CFD-01 | Screen airfoils and full-aircraft geometries, then run three-dimensional viscous CFD on feasible finalists and a common baseline. Include booms, nacelles, stopped rotor, cooling flow, propeller effects and roughness sensitivity. | Lift, drag breakdown, moments, pressure, wake and separation maps versus speed, incidence and sideslip. Resolve relevant low-Reynolds-number transition uncertainty. Compare rotor models and scrutinize unsteady cases where steady predictions fail. |
| CFD-02 | Establish numerical reliability before using small performance differences to rank designs. | At least three systematically refined meshes for representative final cases, domain checks, near-wall resolution, residual and force histories, conservation and time-step sensitivity where applicable. Treat differences within uncertainty as unresolved. |
| STA-01 | Evaluate centre of gravity and inertia for installed component position ranges. Check trim, stall progression, longitudinal and lateral-directional modes, and static restoring tendencies. | Publish sign conventions, neutral point, static margin, derivatives and mode damping. Investigate any divergence and distinguish inherent stability from required active stabilization. |
| ACT-01 | Check steady cruise, proposed 30° bank turns both ways, approach, crosswind trim, gust recovery demands and transition points. Include mixed-axis commands, tilt loads, servo rate, hinge torque and available thrust. | Apply SAF-01 to individual travel, rate and torque demands. Report worst demand per actuator. Check independent roll, pitch and yaw moment availability in hover and through transition. Leave dynamic recovery open where controller behaviour is needed. |
| FEA-01 | Derive load cases from aerodynamic pressure, thrust, torque, inertial loading, gusts, landing and payload restraint. Model both spars, joints, skin, motor mounts, booms and tail with directional printed properties. | Document load envelope, factors, allowables, mesh convergence, reactions, stress, strain, buckling, deformation and clearances. Report margins by failure mode. Unsupported joint strengths remain open. |
| FEA-02 | Calculate modes and forced vibration over rotor speed, tilt angle and payload variation. Include motor imbalance, blade passage, harmonics and unsteady aerodynamic forcing. | Mode shapes, frequency versus RPM diagram, damping sensitivity, forced stress and acceleration at controller, camera and FPGA. Investigate crossings for dwell and fatigue risk. Flag aeroelastic risks for separate flutter assessment. |
| THM-01 | Model losses in motors, ESCs, converters, Pi and FPGA. Couple CFD airflow with solid conduction through mounts, interfaces, heatsinks and the printed structure. | Transient temperatures through ground operation, hover, transition, cruise and landing. Report heat balance, hotspots and margin to component and loaded material limits. Vary airflow, ambient conditions, contact resistance and workload. |
| CPL-01 | Transfer CFD pressures and heat-transfer data to structural and thermal models. Reassess stiffness, stress and modes at operating temperature. Return significant deflections to the aerodynamic model. | Check transferred forces, moments and heat rates. Record coupling assumptions and convergence. Use time-resolved loads for vibration claims. Steady CFD alone cannot establish vibration amplitudes. |

Before selecting a candidate, publish numerical tolerances, design loads, material allowables, damping assumptions and actuator ratings. Where evidence is insufficient, identify the minimum measurement needed and retain uncertainty bounds. Accurate absolute predictions require validation against representative hardware.

## 6. Fault tolerance and emergency recovery

**Change in v0.2** — The routine actuator target drops from 80% to 60%. Candidate selection now includes fault containment, recovery options and protection of the installed payload. Preserve the 60-minute nominal mission. Give protection of people and continued pilot control priority over equipment recovery and the two-hour stretch goal.

### Actuator margins

**SAF-01** — Report the highest utilization of each control and tilt actuator in each load case. Use these proposed ceilings for screening. Flag every exceedance with its duration, affected axis and remaining authority.

| Load case | Proposed ceiling |
|---|---:|
| Steady cruise and trim | 30% |
| Routine manoeuvres, including 30° bank turns | 60% |
| Expected wind disturbances | 75% |
| Exceptional recovery manoeuvres | 90% |

Evaluate travel, rate and torque separately under concurrent loads. Reference control travel to usable deflection from mechanical neutral in the demanded direction, including trim and mixed commands. Use available speed under load and allowable torque for the duty period at the actual voltage and temperature. Account for wear, backlash, supply sag and thermal derating. Do not use stall torque as a continuous rating.

For tilt mechanisms, the scheduled hover-to-cruise sweep may use the full design range. Verify that sweep separately and report remaining corrective travel about each scheduled position. Apply the travel ceilings to corrective demand within that remaining range. Flag any required correction with zero available travel as infeasible. Apply rate and torque ceilings to total demand, including the scheduled motion. Use the routine ceiling for normal transitions.

### Fault containment and recovery evidence

| ID | Requirement | Evidence required for the design review |
|---|---|---|
| SAF-02 | Contain faults across propulsion, actuator, flight-control and payload power domains. | Trace opens, shorts, stalled servos, overloads and backfeed. Show whether the controller, receiver and unaffected actuators stay within voltage limits without resets. Record shared failure paths. |
| SAF-03 | Evaluate a small independent emergency battery with propulsion disabled. Prioritize flight controller, receiver, essential sensors and required actuators. Compare retaining the Pi and KU5P with shedding those loads. | Derive required time from detection through touchdown with contingency. Show transfer interruption, peak current, usable energy, low-temperature and ageing margins, isolation and preflight health checks. Exclude backup energy from MIS-01. |
| SAF-04 | Protect the installed electronics during a belly landing. | Compare sacrificial nose and underside protection, shock isolation, restrained boards, recessed connectors, camera clearance and battery separation. Map impact and sliding loads to the payload mounts. Identify unknown shock limits. |
| SAF-05 | Assess a pilot-directed, motors-off glide to a clear landing strip after loss of main power. | For cruise, both transitions and hover, map recovery feasibility versus height, airspeed, wind, rotor position and available control. Include glide entry, turn losses, flare, touchdown and slide distance. Mark cases with no reachable safe strip or insufficient control. |
| SAF-06 | Assess independent parachute recovery for loss of control, including inadvertent deployment and failure to deploy. | Compare manual and automatic initiation, common power or sensing failures, entanglement, opening loads, drift, impact energy, maintenance and minimum effective height. Give no recovery credit below the supported deployment envelope. |
| SAF-07 | Maintain a failure modes and effects analysis (FMEA) by flight phase. | Record cause, local and aircraft effects, severity, likelihood evidence or uncertainty, detection, mitigation, verification and residual risk. Include actuator jams, free or runaway surfaces, tilt asymmetry, lost pilot link, computing faults and recovery-system failures. |
| SAF-08 | Identify single points of failure and common causes across primary and backup systems. | Trace shared connectors, grounds, regulators, command paths, software and mechanical linkages. Quantify remaining authority after individual actuator failures. Assign each unresolved hazard a mitigation or explicit review decision. |
| SAF-09 | Restrain and electrically protect each installed battery. | Check retention and clearance under flight and emergency impact loads, cable strain relief, abrasion, short-circuit protection and isolation of a damaged pack. Demonstrate that pack movement cannot crush the electronics under assessed loads. |
| SAF-10 | Require independent safety verification before flight. | In this phase deliver a verification plan. Before flight, a reviewer independent of the design work must examine as-built evidence, ground fault tests, recovery limitations and FMEA actions. Record sign-off and resolve flight-blocking findings before release. |

### Selection and resource accounting

Compare passive protection alone, backup power with passive protection, parachute with passive protection and the combined option. Record which failures each option covers and where no recovery is credible. A completed assessment does not establish that a device works. Keep installation decisions open until evidence supports them.

For each candidate, allocate a separate safety subtotal in grams and CAD within the aircraft and build budgets. Include wiring, isolation, restraints and attachment reinforcement. Recalculate centre of gravity, cruise drag, endurance and peak power with each option fitted. Report the maximum affordable safety mass and cost against the mission and budget targets. Carry the selected items into OUT-03 once and link the FMEA and verification plan to OUT-04.

## 7. Deliverables after approval

**OUT-01 — Parametric aircraft.** Supply editable geometry, coordinate conventions, component envelopes, mass and inertia model, material assignments and analysis meshes. Preserve assumptions for Bambu P2S with AMS and Bambu PLA Aero. Allow local PC or fibre-filled reinforcement where justified. Include joined sections in structural assumptions even if the model uses continuous geometry.

**OUT-02 — Reproducible study.** Supply code, environment versions, case manifests, input provenance, solver settings, results, uncertainty plots and a comparison table keyed to requirement IDs. Start in the workspace. Retain a lightweight screening path for the 16 GB M1 Pro. Treat Colab Pro+ as optional and estimate resource use before consuming paid units.

**OUT-03 — Two bills of materials.** Supply mechanical and electrical lists with quantity, part or specification, mass, source, CAD unit cost, extended cost, pricing date, ownership and substitutes. Include filament waste, carbon stock, adhesives, hardware, shafts, bearings, actuators, props, motors, ESCs, sensors, receiver, camera, cooling, regulators, power distribution, protection, connectors and wire. Show taxes and shipping separately. Count carbon at replacement cost even if on hand. Show actual cash outlay separately from replacement value and avoid double counting owned equipment.

**OUT-04 — Integration and review.** Supply power and signal diagrams, peak and average rail budgets, voltage drop, regulator headroom, actuator concurrency, failure effects and a requirements evidence matrix. Conclude with a recommended baseline or explicit infeasibility finding, unresolved risks and the next verification steps.

## 8. Scope boundary and release

Deferred work includes transport packaging, removable wings, production joints, print segmentation, slicer settings, STL files, UV ageing, print warping, controller implementation, visual odometry software and CNN development. Heat-induced loss of structural strength remains in scope.

Before any flight, separately verify as-built mass and balance, structural integrity, vibration, power delivery, cooling, control laws, failsafes, pilot link and applicable Transport Canada and ISED requirements. This study cannot establish flight clearance.

**Review record** — Revision 0.2 awaits owner approval. Record subsequent changes to the mission, reserve, workload, cost basis or operating envelope alongside affected results.
