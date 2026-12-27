# Osprey | First viscous CFD review

**Decision** — Retain both tails. The belly tilt camera remains a practical experiment for visual odometry. The nose mount is the lower-drag *candidate* in these comparisons, subject to the long camera lead. A05 is a fairing hypothesis to retest. Do not freeze the design or buy hardware on these results.

## A03 and A04

At 14 m/s, 6° incidence and neutral controls the six flow fields reach stable integrated loads under first-order momentum convection. The H-tail reduces computed drag by about 0.44 N versus the V within each camera family. The V shows a smaller pitch moment about the common datum. Matching pitch trim could change the drag ordering. The taller skids and external camera are included together, so the approximately 0.42 N difference between nose and belly cannot be attributed to camera position alone. Changing the tail also changes the simplified hinge and exposed surface geometry. The fixed A03 camera serves as the reference.

The six cases generate less lift than the aircraft weight. Comparing their untrimmed drag directly to available battery power would misstate level-flight performance. Earlier analytical estimates relied on lower assumed drag. This screening raises a material endurance risk that needs a higher-resolution calculation and measured power data.

## First geometry update

The coarse pressure field places an aft-facing low-pressure region behind the operator-accessible pod. A05 stretches the exterior aft of x = 317 mm by 2.5× along x alone. The tip moves from about 380 to 475 mm, leaving the main bay, rotor station, camera and skids fixed. This is a surface-mesh experiment. The extension projects underneath the parked rear rotor disk in plan view. Hover blockage, deflection clearance, pod separation, changes to mass and CG, and the added skin require review before updating CAD. No changes to the A03 or A04 archives.

For both 45° belly V layouts, linearly interpolate only within the final 6° and 8° load ranges. The 3.805 kg reference requires 37.327 N. The apparent bracket during the early iterations disappeared as lift declined. The common 35 N case is diagnostic only. This holds lift fixed but leaves a residual pitch moment. The interpolation uses only two angles. The drag difference must exceed the numerical sensitivity to count as an improvement. Compare the common-lift rows of matched.csv and the geometry windows in zones.csv. Power in matched.csv is drag × speed, then optionally divided by the earlier assumed 0.67 efficiency. It excludes trim, installation effects, auxiliary load, wind, manoeuvring and transitions.

## What stops the ranking

The grid comparison and momentum-scheme change do not establish better than 2% resolution. In particular, the coarsest grid did not stabilize under the declared window check and the linear upwind restart showed large changes in lift. Do not treat that restart as an alternative performance prediction. The pressure viewer includes its final snapshot for diagnosis. The baseline upwind scheme can introduce substantial artificial drag. Avoid treating the spread as a calibrated confidence interval.

A credible next iteration needs geometry-specific leading and trailing edge refinement, resolved boundary layers and transition sensitivity, a larger-domain repeat and stable higher-order force histories. Repeat at matched lift and zero net pitching moment. Check alternate camera angles, propeller wakes and parked blade orientation before wind and lateral stability work. Candidate selection still requires the 60% routine actuator constraint and a new mission-energy calculation. Two successive improvements below 2% would count as design convergence only after numerical uncertainty is demonstrably below that scale. No such claim is made here.

## Reading the files

Open pressure.html in a WebGL browser. Choose a case, rotate or switch between top and belly, and use Mesh to inspect surface resolution. The colour range clips extreme values. See METHODS.md for assumptions, HOWTO.md for reproduction, results.csv for coefficients and forces, quality.csv for convergence gates and evidence/ in the download for solver histories.

## Numerical record

| Case | Drag N | Lift N | Pitch coefficient | Window test |
|---|---:|---:|---:|---|
| A03 H | 9.05 | 32.60 | −0.0288 | Pass |
| A03 V | 9.48 | 32.45 | −0.0132 | Pass |
| A04 belly H | 9.56 | 33.10 | −0.0317 | Pass |
| A04 belly V | 9.99 | 32.94 | −0.0150 | Pass |
| A04 nose H | 9.14 | 32.63 | −0.0272 | Pass |
| A04 nose V | 9.58 | 32.52 | −0.0139 | Pass |
| A05 taper V | 9.70 | 32.94 | −0.0070 | Pass |

The aft-window pressure contribution falls from 0.430 to 0.100 N in the final snapshots. The 0.29 N whole-aircraft difference at 6° is smaller than the 0.58 N change from the intermediate to the finer belly V grid. At 8° both runs miss the pitch threshold. The interpolated 35 N drag change from 11.28 to 10.56 N is exploratory. The last mean lifts at 8° were 35.8 and 36.8 N, both short of 37.33 N.

The earlier analytical L/D around 10 should not be used to size propulsion. This first pass gives roughly 3.3–3.6 at 6°, with unresolved numerical drag and simplified bluff geometry. The two models disagree far too much to forecast endurance. The next check should isolate the wing alone and compare its low-Re polar against independent data before fitting a new aircraft power budget.
