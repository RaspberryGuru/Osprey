import csv
r=list(csv.DictReader(open('results.csv')))
assert len(r)==12 and all(x['mesh_OK']=='True' for x in r)
print("""# Osprey M4.2  |  H-tail cruise study

**Decision — retain the rounded pod for another test alongside A04.** The wing validation gate remains open. Do not select a fairing or tip from this screen, estimate endurance from these loads or freeze the structure.

## Airframe comparison

At 14 m/s and 6° the nominal 37.33 N weight requires CL 0.781. None of these designs carries that weight at this operating point. The cases share a 1.8 m span, H-tail and belly camera at 45°. Each row adds one change to the previous geometry. Delta drag is relative to that preceding row at fixed incidence. Remeshing contributes to every difference.

| Geometry | Lift N | Drag N | Δ drag | L/D | Cm | Window check |
|---|---:|---:|---:|---:|---:|---|""")
for i,x in enumerate(r[8:]):
 d=float(x['CD'])
 delta=f'{100*(d/prev-1):+.2f}%' if i else '—'
 print('|',x['case'],'|',*(f"{float(x[k]):.3f} |" for k in ['L_N','D_N']),delta,'|',*(f"{float(x[k]):.4f} |" for k in ['LD','Cm']),x['pass_windows'],'|')
 prev=d
print("""
- **Base** uses the A04 belly configuration. **Round** replaces the pod with a 206 × 162 mm fourth-power superellipse and elliptical end tapers of 137 and 167 mm. The change includes the afterbody length and skid seats, so it cannot isolate corner radius alone.
- **Root** adds a shoulder under the wing between x = 11 and 227 mm, extending to 214 mm from centre at its widest. Its change in pitching moment warrants a trim check. Split the shoulder at the pod interface before mechanical design.
- **Tip** bends the outer 120 mm upwards by 52 mm and aft by 24 mm quadratically. Projected span stays fixed. Spar termination, control surface clearance and bending loads need rechecking.
- **Service access** — fit.csv checks individual A04 boxes against the analytical rounded loft. The smallest uniform box expansion before contact is 14.86 mm for the emergency battery. The lid and all six catch envelopes exceed the loft. Retain a flat top ledge, recess the catches and check latch travel. This test excludes wall thickness, neighbouring equipment, wire bends, the external camera, GNSS and removal paths.

## Isolated wing and section checks

| Case | Cells | Mean y+ | CL | CD | Δ lift % | Δ drag % | Window check |
|---|---:|---:|---:|---:|---:|---:|---|""")
for x in r[:8]:
 print('|',x['case'],'|',int(float(x['cells'])),'|',*(f"{float(x[k]):.5f} |" for k in ['mean_yplus','CL','CD','lift_change_pct','drag_change_pct']),x['pass_windows'],'|')
print("""
W12, W16 and W20 use a straight quarter-chord, untwisted NACA 2412 wing tapering from 260 to 190 mm. Nominal finest pre-layer sizes are 7.81, 5.86 and 4.69 mm. Four prism layers requested, 3.49 to 3.73 achieved on average. Mean y+ crosses the buffer region. Drag falls 7.8% from W16 to W20 relative to W20. Lift changes direction with refinement. There is no credible extrapolated limit here.

LW cases continue the corresponding W case with linear upwind momentum and lower relaxation for another 160 iterations. LW20 passes the window check, but LW16 drag is 12.2% above LW20 and LW16 fails the window check. The difference mixes drift and mesh effects. S42 and S43 are separate 2D Gmsh sections at 4° and Re ≈ 210,000 with low mean y+. Both fail the force check after 480 iterations. The XFOIL section at 4° gives CL 0.691 and CD 0.01131. Unsteady separation, transition assumptions and solver behaviour remain unresolved.

An independent nonlinear lifting-line calculation using 48 odd harmonics at 6° gives CL 0.70684 and CD 0.03229 including 0.02070 induced drag. W20 is 19% lower in lift and about twice as high in drag. XFOIL 6.99 polars at Re 170k, 210k and 250k use Ncrit 5 with interpolation across missing samples. The Debian build ran with the Fortran floating-point trap setter disabled. The parser checks finite polar values and angular coverage. This is a model comparison only. Experimental validation requires measured data with matching geometry, Reynolds number and surface condition.

## How to interpret the results

OpenFOAM v1912 simpleFoam, incompressible steady SST, density 1.204 kg/m³, kinematic viscosity 1.51e−5 m²/s. The 3D cases mirror the positive half about the centreline. Full loads use 0.405 m². Moment reference is (79, 0, −52) mm about +y. Airframe runs use W12 resolution and first-order upwind momentum. Surface construction uses a 1.6 mm voxel grid with smoothing and simplification. The rear rotor is parked, forward blades omitted, with no powered wake, pitot, GNSS or asymmetric loading. No trim, gust or transition flight is simulated.

The table uses the last 20 iterations. Passing requires less than 1% lift and drag change versus the previous 20, absolute Cm change below 0.002 and final local continuity error below 0.0001. This tests short-term drift only. See histories.png for longer trends. Osprey.html displays the final wall pressure snapshot for each 3D run, including failed checks. Its geometry mode shows the source surface. STLs are solver inputs in metres and unsuitable for printing.

## Next decision

Resolve the section discrepancy with a body-fitted wake mesh and time-resolved forces if oscillations persist. Repeat the wing with consistent near-wall treatment. Require drag sensitivity below 2% before interpreting small design gains. Then trim Base and Round to the same lift and zero pitching moment across cruise speeds, remesh the finalists and test shallower shoulders and smaller tip bends independently. Only count two consecutive gains under 2% toward stopping once numerical sensitivity is controlled. This batch is a cumulative screen, with no gradient optimum claimed.
""")
