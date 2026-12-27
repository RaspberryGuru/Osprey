# Osprey · Initial energy and recovery study

The owner approved SRS v0.2 as written in fc63c15. This note records subsequent operating preferences separately. All results below are conditional arithmetic, with no performance credit assigned to any layout.

## Automatic recovery preference

The owner prefers an autopilot to handle loss of propulsion even if the pilot link also fails. Keep the pilot-directed case in SAF-05 as a comparator. Evaluate automatic recovery independently. Neither case has been demonstrated. Retain VLOS operations and pilot intervention when available.

The first question is which processor owns each recovery function. If stabilization, navigation and a validated emergency landing function all reside on the flight controller, losing the CNN workload need not disable them. If visual navigation or landing-site selection requires companion processing, include the camera, relevant compute, interconnects and power conversion in the critical path. Until the firmware, board and sensor dependencies are verified, give neither architecture recovery credit. A powered companion cannot replace a reset flight controller or unpowered servos.

Review simultaneous power and link loss separately from link loss alone, propulsion loss with avionics intact, and a failed actuator. Require evidence of continuous control through transfer, adequate actuator peak current and retained navigation. Check unexpected restoration of power or radio control in simulation before physical tests. A power reserve cannot guarantee glide entry from hover, a reachable clear strip or recovery from a jam. Leave low-altitude cases open.

For an illustrative three minutes, a 20 W critical load consumes 1 Wh. Adding 30 W for companion processing brings that to 2.5 Wh. These battery-side energy values exclude contingency and derating. Duration and loads are sensitivity inputs only. Peak supply and transfer limits could dominate sizing.

## One-hour mission

Run `python3 study/screen.py` from the repository root. The script regenerates 432 nominal mission scenarios and 36 emergency energy cases. All non-SRS inputs are assumed sensitivity points. They are neither measured nor probability weighted.

Assume 90% of 216 Wh is accessible, reserve 20% of that amount, then subtract 2 Wh for ground use. This leaves 153.52 Wh airborne. Assume 400 W vertical propulsion for two minutes, 300 W transition propulsion for one minute, and 10 W avionics and actuation throughout. Mean cruise propulsion includes turns. Compute includes camera and cooling. Count conversion losses within each battery-side load.

| Mean cruise propulsion | Maximum sustained compute for 60 min | Margin with 30 W compute |
|---:|---:|---:|
| 60 W | 68.19 W | +38.19 Wh |
| 80 W | 49.19 W | +19.19 Wh |
| 100 W | 30.19 W | +0.19 Wh |
| 120 W | 11.19 W | −18.81 Wh |

The 100 W case is too close to distinguish from a shortfall. Increasing vertical and transition power to 600 and 450 W consumes another 9.17 Wh. Reducing accessible capacity to 80% alone costs 17.28 Wh. The backup source contributes nothing to nominal endurance.

## Evidence still needed

Prioritize loaded pack capacity, installed compute draw and propulsion efficiency at cruise. Next compare the eight geometries at equal payload with backup mass included. This calculation does not resolve voltage sag, peak current, flight dynamics, thermal limits, wind, CFD, structural margins or hardware selection. MIS-01 and SAF-03/05 remain open.
