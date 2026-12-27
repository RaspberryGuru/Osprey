# Osprey M4.6 | Did lowering the wing help?

**Keep the low placement for the next prototype study. Revisit the root shape.** The height-only control showed the clearest improvement. The actual A06 advantage is too small to distinguish confidently from numerical and trim effects.

## Equal-lift comparison

Interpolated from independent 6° and 9° steady runs at 14 m/s, targeting 37.33 N with no elevator adjustment. Gains refer to drag reduction from A05 on the same grid.

| Shape | Coarse drag N | Refined drag N | Refined incidence | Gain, coarse | Gain, refined |
|---|---:|---:|---:|---:|---:|
| A05 high reference | 10.249 | 10.287 | 8.09° | — | — |
| H60 low, original roots | 9.890 | 9.936 | 7.98° | 3.50% | 3.42% |
| A06 low, integrated roots | 10.021 | 10.176 | 8.42° | 2.22% | 1.09% |

On the refined grid, H60 saves 0.352 N while A06 saves 0.112 N. Multiplying by flight speed gives approximately 4.9 W and 1.6 W of aerodynamic power respectively. These differences exclude propulsive efficiency and trim. They cannot be translated into battery endurance yet.

## Why the comparison changes

At 9° on the refined mesh, A06 cuts drag by 0.310 N but loses 1.120 N of lift relative to A05. Around the pod and roots, the pressure contribution drops by 0.248 N in drag and 0.978 N in lift. H60 cuts drag by 0.278 N and gains 0.392 N of lift. Its centre region alone gains 0.398 N of pressure lift. These are spatial diagnostics, not isolated component tests.

A06 needs roughly 0.32° more incidence than A05 to recover lift. Its lower drag at fixed incidence therefore overstates the equal-lift benefit. The move from H60 to A06 changes the external root profile and the intersection with the pod. The subtraction does not measure the aerodynamic cost of a removable lid or the structural merit of either joint.

## Confidence and next iteration

All 15 runs passed the last-two-window checks. Equal-lift drag changed by 0.37% for A05, 0.46% for H60 and 1.52% for A06 between grids, relative to the finer result. The 1.52% shift exceeds A06's 1.09% estimated benefit. A separate correction using a wider lift slope reduces that benefit to roughly 0.33%. H60 remains ahead. See matched.csv, sensitivity.csv and balance.csv for the assumptions behind each comparison.

Pitch remains sensitive. At equal lift A06's pitch coefficient about the shared wing reference changes from +0.0299 to −0.0056 with refinement. This is not a stability or trim pass. The aircraft CG and thrust line need updating before estimating elevator drag. Two meshes are insufficient to demonstrate full convergence. No design gains are credited toward the stopping condition.

The next geometry worth testing is an integrated A06 roof with the exposed shoulders reshaped toward H60. Keep the spar channels and open-top tub. Preserve the 60 mm drop and compare the new root against A06 at matched lift and zero pitch moment. H60 is an aerodynamic control only. Its overlapping solids are not a mechanical design.
