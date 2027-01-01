# Cruise blade-element model

Use the measured maps for the covered propellers and operating points. The analytical model estimates radial loading for those cases and screens generic blades. All analytical results describe a single isolated rotor in positive, uniform axial inflow. Power is shaft power before motor and ESC losses. No hover, transition, blade strength or motor limits are inferred.

## Inputs and output

Call `bladeElement(prop, rpm, speed, rho, count = 24)` with positive RPM, m/s and kg/m³. Diameter is in inches, with `diameterIn` overriding the nominal diameter if present. Each geometry station gives normalized radius, chord divided by radius and blade setting angle in degrees. The active interval follows the tabulated blade with a minimum hub radius of 0.1 R. An empty table requires a separately identified geometry proxy.

The result includes signed thrust in N, torque in N·m, shaft power in W, warnings and annular loads for all blades together. The ring variables `vi` and `vt` are induced velocities at the disk in m/s, positive downstream and with rotation. They belong to the raw blade solution. Rescaling thrust or torque to measured totals requires a separate induction estimate. Blade twist and incidence are in degrees. Other ring quantities use SI.

`syntheticProp(diameter, pitch, blades)` generates a generic 7–12 inch blade with pitch in inches, two or three blades, constant geometric pitch near 75% radius and an unloaded root and tip. It keeps blade chord unchanged when changing blade count. It represents no specific purchasable propeller.

## Method

Each annulus uses linear geometry interpolation at its midpoint, a Prandtl hub and tip factor F and 30 bisection steps for inflow angle φ in (0, π/2). With U = Ωr, axial speed V, k = Bc/(8πrF), s = sin φ and h = cos φ, the solver uses

    Cn = Cl h − Cd s
    Ct = Cl s + Cd h
    U (s² − k Cn) − V (s h + k Ct) = 0
    W = (V s + U h) / (1 + k Cd / s)
    vi = W s − V
    vt = U − W h
    dT = ½ ρ W² B c Cn dr
    dQ = ½ ρ W² B c Ct r dr

The convergence check compares dT and dQ/r against 4πρr F (V + vi) dr times vi and vt respectively. Maximum residual normalized by ½ ρ W² B c dr must be ≤ 2 × 10⁻⁵, with a 1 μN normalization floor. Convergence checks these equations only. Heavily braked annuli, post-stall sections, low Reynolds numbers and high tip Mach numbers warrant caution.

The approximate section polar uses an uninduced chord Reynolds number limited to 10,000–400,000. The output Reynolds number uses the induced speed W and viscosity 1.81 × 10⁻⁵ Pa·s. The polar soft-limits lift, applies a quadratic drag penalty and blends toward a flat-plate model from 12° to 32° effective incidence. A coarse search on the two 10-inch APC Thin Electric props selected an effective zero-lift angle of −3.75° and minimum drag coefficient 0.024 at Reynolds number 100,000. It minimized pooled relative squared thrust and power errors. Both constants absorb geometry and model error and are not measured airfoil properties.

## Checks

Run `node test_bemt.js` with Node 18+ and the supplied catalogue. The test checks all 27 tabulated blade geometries for numerical convergence at one condition. It also solves 12 generic cases at 4.17 N, 15 m/s and 1.204 kg/m³, using 5-inch pitch, diameters from 7 to 12 inches and both blade counts. At matched RPM, changing from 24 to 96 annuli changed thrust by at most 0.24% and power by 0.32%.

The comparison below uses UIUC Propeller Database Volume 1 APC Thin Electric points at their recorded RPM with J ≥ 0.25, CT ≥ 0.03 and J CT / CP ≥ 0.45. It reconstructs η from the catalogue coefficients. Rounding removes one borderline point relative to filtering by the archive's separate η column. Each point receives equal weight.

| Diameter | Points | Mean absolute relative CT error | Mean absolute relative CP error | Mean absolute η error |
|---|---:|---:|---:|---:|
| 10 in, calibration | 121 | 9.2% | 7.3% | 1.73 percentage points |
| 9 and 11 in, outside fit | 422 | 12.0% | 10.1% | 1.82 percentage points |

Those errors describe one product family and selection of operating points. The curves share test conditions. Neither the radial distribution nor generic three-blade predictions have independent local flow validation. Small predicted changes between generic blades should be treated as hypotheses. The code never extends a measured map beyond its data.
