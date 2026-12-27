# Osprey M4.7 | A07 and the wing root fillet

**Keep A07 as the baseline.** It retains the integrated roof and recovers the cruise benefit seen with the H60 control. The 50 mm rolling-ball fillet does not earn a design change on aerodynamic grounds.

Ten new OpenFOAM simulations cover A07 and its filleted variant R50. Eight archived A06 and H60 cases supply the references. All four use 14 m/s with a fixed elevator. Drag below is interpolated to the same 37.33 N lift between the 6° and 9° solutions.

| Shape | Coarse drag (N) | Refined drag (N) | Refined angle | Refined L/D | Refined Cm |
|---|---:|---:|---:|---:|---:|
| A06, shallow roots | 10.021 | 10.176 | 8.42° | 3.67 | −0.0056 |
| H60, original roots | 9.890 | 9.936 | 7.98° | 3.76 | −0.0167 |
| A07, integrated roof | 9.769 | 9.861 | 7.91° | 3.79 | −0.0144 |
| R50, blended A07 | 9.769 | 9.854 | 7.94° | 3.79 | −0.0154 |

![Matched drag](Drag.png)

## Why A07

On the refined grid, A07 and A06 have almost exactly the same drag at 9° (10.565 N each), but A07 produces 1.73 N more lift. It can meet the target at roughly half a degree less incidence. The resulting drag reduction relative to A06 is 2.52% coarse and 3.09% refined. The latter corresponds to 4.41 W of aerodynamic power. Battery endurance depends on additional losses and loads.

The H60 and A07 input surfaces almost overlap, with only 0.28 mm mean separation in the root box. The 0.122 N apparent A07 advantage on the coarse grid falls to 0.075 N on the refined grid, smaller than A07’s 0.092 N shift between grids. Treat H60 and A07 as close. A07 provides a mechanical way to retain the shape. These calculations do not establish a drag advantage for the lid itself.

## Fillet test

![Section cuts](Sections.png)

R50 fills the lower shoulder with an approximate tangent blend. At 9° on the refined grid it reduces drag by 0.022 N and lift by 0.082 N. Matching lift leaves only 0.0064 N less drag (0.065%, about 0.09 W). On the coarse grid the sign reverses, with 0.0007 N more drag. A small same-angle reduction should not be counted as a cruise saving without checking the lost lift.

![Root mesh resolution](WallCuts.png)

The extra pair at 8° halves the coarse cell spacing around the roots. A07 gives 9.725 N drag and 37.850 N lift. R50 gives 9.686 N drag and 37.779 N lift. Using the main-grid lift corrections gives a possible 0.025–0.026 N drag reduction, about 0.25–0.27% or 0.34–0.37 W. This is a single-incidence sensitivity check. It cannot independently establish the equal-lift effect. The local grid also captures more of the shape. The area-weighted 95th percentile of the A07-to-R50 surface distance is 6.54 mm in the input, 3.96 mm on the coarse wall, 4.78 mm on the refined wall and 5.89 mm on the locally refined wall.

The refined pressure integral over the root box decreases by 0.023 N of drag at matched lift. Changes elsewhere and the remaining drag offset most of that local gain. The partition is a diagnostic and cannot isolate a causal mechanism. R50 remains a candidate for a future higher-resolution test if the joint needs a structural radius anyway.

## Confidence and next decision

All 18 cases passed the two-window screening checks. Reprocessing the archived refined references at 160 iterations changes the matched A06 drag by 0.0014 N and H60 by 0.0002 N compared with their 320-iteration results. The larger uncertainty is spatial resolution. The grids use first-order steady SST and wall functions. Near-wall resolution varies and the simplified hardware and unsimulated propwash affect the absolute loads.

A07’s pitch coefficient at the comparison load changes from +0.0111 to −0.0144 between grids. At the common reference, an ideal extra tail force to balance the refined solutions changes the A07–A06 drag saving to 0.289 N and the R50–A07 saving to 0.0034 N before elevator drag. This calculation does not establish trim. Update the CG and test actual elevator deflections at matched lift and zero pitching moment before crediting endurance, stability or an optimisation stopping criterion.

The pressure viewer opens at the local 8° A07 case. Choose **Roots** and **Show R50** to compare the same angle and grid. **Shape / Cp** alternates the sealed input and solver pressure surface. See METHODS.md for conventions and reproduction steps.
