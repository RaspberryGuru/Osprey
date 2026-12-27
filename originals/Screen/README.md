# Osprey | H-tail screening before CFD

Run `python screen.py` and `python -m unittest` with Python 3.11+, NumPy 2 and SciPy. The script overwrites the four CSVs beside it. Edit the grids in run() or call wing() and pod() independently. All data inputs are bundled. No mesher, GPU or network required.

## What to send to CFD

Start with the M4.2 Round control and the pod-only change in shortlist.csv. Hold wing incidence, belly camera, H-tail and propulsion geometry consistent and compare at matched lift after trim. Then test 2° linear washout separately and in combination if the solver can distinguish the effect. Keep the existing straight tip and unblended shoulder during those comparisons. Curved tips and junction fairings need separate paired runs because this model misses those interactions.

The candidate pod is 184 × 162 mm, with a cubic superellipse instead of fourth power. Its nose and aft tapers are 220 and 250 mm. Estimated wetted area falls from 0.581 to 0.497 m². The model favours longer tapers partly because they remove surface area. Verify pressure recovery and camera, skid and dock interfaces before accepting this ranking.

## How it works

- pods.csv contains 708 of 960 lofts passing an 8 mm uniform expansion of each of seven A04 equipment boxes. Of these, 411 pass 12 mm. Equipment positions are fixed. No lid, catches, harness, external sensors, connectors, wall or installation paths are checked. Retain the ledge redesign from M4.2. Stations run from −467 to +465 mm, top at −29 mm. The end sections scale by sqrt(1−u²) with u increasing from zero to one along each taper.
- Pod drag uses integrated triangulated area, turbulent flat-plate friction and a conventional fuselage form factor using equal-area diameter. The shortlist takes the longest aft taper within 3% of minimum estimated pod drag among 12 mm fits, breaking ties by drag. The padding and 3% band are screening choices. Pressure separation, print roughness and wing shielding could change the ranking.
- wings.csv ranks 50 NACA 2412 wings at 14 m/s and 37.33 N wing lift. Fixed span 1.8 m, root chord 260 mm, straight quarter chord. Negative twist lowers tip incidence. A 12-term symmetric lifting-line solve fixes the first harmonic to meet load and solves for root angle and remaining harmonics. Profile drag uses M4.2 XFOIL Ncrit 5 polars at Re 170k, 210k and 250k interpolated on common angles. Final solutions outside table bounds are rejected.
- Independent component scores represent 35,400 pairings by addition. Only four are materialized in shortlist.csv. Partial drag excludes tail, booms, nacelles, camera, skids, propellers, trim and interference. No weight changes, flight stability, structural strength or endurance are inferred. The previous unconverged CFD was excluded from calibration.
- sensitivity.csv repeats the 190 mm tip at 24 harmonics and ±10% load. At nominal load, 2° washout saves about 0.018 N but raises required root angle by 0.90°. Going to 3° saves only another 0.004 N. The 2° choice is the initial grid boundary, not a proven optimum. The small predicted benefit could disappear with trim.
- Tests check agreement with M4.2 lifting line at 6°, fit boundaries, wing resolution and pod area refinement. These are numerical consistency tests only.
