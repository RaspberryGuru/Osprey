"""Offline report assembled exclusively from the local runs and the two archived A07 benchmarks."""
from pathlib import Path
from interactive import widget
import csv,base64,html
def read(f):
    return list(csv.DictReader(open(f)))
def picture(name,alt):
    return '<img alt="'+alt+'" src="data:image/png;base64,'+base64.b64encode(Path(name+'.png').read_bytes()).decode()+'">'
def table(keys,rows):
    return '<div class="scroll"><table><thead><tr>'+''.join('<th>'+x+'</th>' for x in keys)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+str(x)+'</td>' for x in row)+'</tr>' for row in rows)+'</tbody></table></div>'
def f(x,places=3):return f'{float(x):.{places}f}'
s={r['case']:r for r in read('sections.csv')}
names={'6_base_0_1_8_600_30T':'Reference grid','6_base_0.5_1_8_600_30T':'Move grid vertically by 3 mm','6_base_0_1.5_8_600_30T':'Enlarge planar box by 50%','6_basenodamp_0_1_8_600_30T':'Remove far-field damping','6_seal_0_1_8_600_30T':'Reflect on thin crossings too','6_native_0_1_8_600_30T':'Use smooth design equation'}
a=[]
for code,name in names.items():
    q=s[code]
    a.append([name,f(q['CL']),f(q['CD']),f(q['drift_pct'],2)+'%',f(q['RMS_pair_gap'])])
wall=read('fitted.csv')
wm=[]
for q in wall:
    if not q['case'].startswith('Wall'):continue
    wm.append([f(q['min_ds'])+' – '+f(q['max_ds']),f(q['max_dy']),f"{int(q['cells']):,}",f(q['CL_551_600']),f(q['CD_551_600'],4),f(q['drift_pct'],2)+'%'])
short=[]
for code in ['6_base_0_1_8_600','3_base_0_1_8_600','6_seal_0_1_8_600','3_seal_0_1_8_600','6_native_0_1_8_600','3_native_0_1_8_600','1.5_native_0_1_8_600']:
    if code not in s:continue
    q=s[code]
    short.append([('Extra thin crossings' if 'seal' in code else 'Design equation' if 'native' in code else 'Stored STL'),f"{float(q['dx_mm']):g}",f(q['CL']),f(q['CD']),f(q['drift_pct'],2)+'%'])
doc="""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Osprey A07 · Lift audit</title>
<meta name="viewport" content="width=device-width,initial-scale=1"><style>
*{box-sizing:border-box}body{margin:0;font:17px/1.6 system-ui,sans-serif;color:#182f45;background:#edf2f5}article{background:white;max-width:1060px;margin:auto;padding:5% 6%;box-shadow:0 3px 24px #1639510c}h1,h2,h3{line-height:1.2;letter-spacing:-.025em}h1{font-size:clamp(32px,4vw,48px);margin:14px 0 22px}h2{font-size:27px;margin:48px 0 14px;border-top:2px solid #e6edf2;padding-top:22px}h3{font-size:21px;margin-top:1.7em}header{font:700 13px system-ui;letter-spacing:.12em;color:#04766e}p,li{max-width:82ch}li{margin:.6em 0}strong{color:#102f47}div.note{border-left:4px solid #087d73;background:#edf7f5;padding:15px 20px}img{width:100%;display:block;margin:14px auto}small{font-size:14px;color:#4c6275;display:block;margin:.7em auto 1em}table{width:100%;border-collapse:collapse;font:15px/1.5 system-ui;font-variant-numeric:tabular-nums}td,th{padding:10px 8px;text-align:right;border-bottom:1px solid #dce6ed;white-space:nowrap}td:first-child,th:first-child{text-align:left}th{color:white;background:#16384c}tbody tr:nth-child(even){background:#f5f9fa}.scroll{overflow:auto;margin-top:1.4em}nav a{color:#086962;text-decoration:none;font-size:14px;display:inline-block;margin-right:20px;border-bottom:1px solid #90bdb7}details{padding:.6em 0}summary{color:#006d65;font-weight:bold;cursor:pointer}footer{font-size:14px;margin-top:36px;color:#566879}@media print{body,article{margin:0;padding:0;background:white}body{font-size:11pt}img,table,tr,.note{break-inside:avoid}h2,h3{break-after:avoid}nav{display:none}th{color:#102f47}} </style></head>
<body><article><header>OSPREY &nbsp; / &nbsp; M5.3 &nbsp; • &nbsp; A07 SOLVER AUDIT</header>
<h1>Why the lattice model loses lift</h1>
<div class="note"><strong>Keep the design search on hold.</strong> The lattice model produces too little pressure difference across the front of the wing relative to the fitted-mesh model. Independent momentum checks reproduce the low force. The coarse wing boundary and grid placement deserve priority, and grid transfer needs a separate repair.</div>
<p>The supplied L4 log reports <b>12.082 N</b> for the 6 mm FP64 air2 case. The archived OpenFOAM pilot gives <b>38.176 N</b> at the same 14 m/s and 8° incidence. The gap is 26.094 N, or 68.4% of the OpenFOAM estimate. Neither full-aircraft number has experimental validation. This audit uses the supplied air2 log, archived fields and new CPU tests. It does not include a completed air3 or fine result.</p>
<nav><a href="#forces">Forces</a><a href="#boundary">Boundary tests</a><a href="#refine">Local refinement</a><a href="#transfer">Grid transfer</a><a href="#plan">Next run</a></nav>
<h2>The strongest evidence comes from changing one section grid</h2>
<p>Holding the smooth design profile, speed, incidence and collision model fixed, the section lift coefficient rose from <strong>0.232 to 0.338 to 0.727</strong> as spacing fell from 6 to 3 to 1.5 mm. This isolates sensitivity to lattice resolution, including the smaller time step, wall alignment, relaxation and effective subgrid dissipation. It does not isolate a single mechanism. The 1.5 mm case still has <strong>8.25% lift drift</strong>, compared with a 5% target, and its drag coefficient is three times the finer fitted estimate. It is too early to call the solution converged.</p>
"""+picture('resolution','Section lift coefficient traces for the smooth wing at three grid spacings')+picture('lift','Wing profiles, pressure difference and section lift coefficients')+"""
<h2 id="forces">01 &nbsp; Check the force before changing the grid</h2>
<p>Both full-aircraft inputs have the same 99,648 surface triangles. Both use 1.204 kg/m³, the same freestream direction and a mirrored half-model. For the lattice solver, the physical force factor is 2ρ Δx⁴ / Δt². The lift axis is (−sin α, 0, cos α). OpenFOAM uses 0.2025 m² on the half-model and its dimensionless coefficients are converted with 0.405 m² for the full aircraft. The area normalization and signs agree.</p>
<ul><li><b>Full A07 startup.</b> I replayed ten 6 mm steps with the unmodified CPU kernel in a cropped, grid-aligned box before disturbances reached its edges. The first four steps reproduced the stored anchors. The largest absolute discrepancy between the wall lift and the fluid momentum change was 1.39 × 10⁻¹⁰ N or less. This checks the early discrete impulse, including the symmetry plane. It cannot validate the developed flow.</li>
<li><b>Developed section.</b> On a spanwise-uniform D3Q19 section I integrated momentum through a rectangular contour around the wing and included the fluid momentum stored inside. This avoids using the wall force in the check. Mean lift and drag coefficients agreed with wall exchange within 10⁻¹² on the instrumented 6 and 3 mm cases. Both calculations can agree even when the wall physics is wrong.</li>
<li><b>OpenFOAM cross-check.</b> I independently integrated the final kinematic pressure on all 14,362 body faces at 1 s. Mirrored pressure lift was 38.224 N, while the force object reported 38.178 N including shear. The 0.046 N difference is small compared with the gap. The reported time mean over (0.6, 1.0] s was 38.176 N. The pilot used k–ω SST, upwind convection and a coarse wall mesh with a mean reported y⁺ of 24.3 and a maximum of 308. Its absolute accuracy remains uncertain.</li></ul>
<h3>Where the load goes missing</h3>
<p>At 600 mm outboard, the 30-transit 6 mm lattice result has a mean lower-minus-upper pressure coefficient of <b>0.770</b> across the first 25% of chord. The finer fitted calculation gives <b>1.644</b>. Both weaker upper-surface suction and lower pressure beneath the wing contribute. Across the aft quarter the corresponding values are 0.094 and 0.143. The lattice estimate samples the nearest fluid nodes with paired time samples. The fitted calculation uses final wall pressure. The first-quarter comparison locates a discrepancy but cannot measure the true wall-pressure error.</p>
<h2 id="boundary">02 &nbsp; Move the wall relative to the lattice</h2>
<p>Each row uses a 6 mm lattice and 30 chord transit times. The baseline section comes from the stored surface at y = 600 mm. All rows except the last keep this geometry. The box is normally about six chords long and four high. The shifted run changes only the grid origin relative to the profile.</p>
"""+table(['Change from baseline','Cₗ','Cᴅ','Lift drift','Pair RMS'],a)+"""
<small>Section coefficients use the local chord, with no finite-wing correction. Each mean uses the final 15 transits. Drift compares its two halves. Pair RMS measures adjacent-step lift oscillation in coefficient units. Low drift can coexist with severe alternation.</small>
<p><b>Moving the grid by 3 mm changes mean lift by 22.8%.</b> The larger domain changes it by about 3.1% and removing the sponge by 1.4%. The latter retains equilibrium incoming populations. Domain size remains a check for the real 3D run. The low lift also occurs without any coarse-to-fine interface.</p>
<p>The surface conversion voxelized the joined geometry at 1.6 mm before smoothing and decimation. That operation introduced visible steps. Reinstating the analytic wing at the same 6 mm spacing did not recover the missing lift. The source surface and the volume grid both matter.</p>
<h3>Where a wall can be skipped</h3>
<p>The production kernel reflects a link only if its upstream endpoint is solid. Some links enter and leave a thin object with both endpoints in fluid. For x &lt; 300 mm and y &gt; 510 mm in the half model, I found 108 skipped vertical crossings against 1,947 blocked paths at 6 mm, and 113 against 8,099 at 3 mm. The corresponding shares are <b>5.26%</b> and <b>1.38%</b>. These are projected link counts, not lost lift fractions. Most missed outer-wing links lie aft.</p>
<p>Reflecting at the nearest crossing on both sides of these features produced mixed results. In a separate short test, restoring local mass through the rest population changed the 6 mm mean from 0.268 to 0.292 while the lift was still drifting. Neither intervention alone closed the gap. The interpolation rule can conserve momentum exchange and still have a local mass defect.</p>
"""+widget()+"""<h3>Short spatial checks</h3>
"""+table(['Section surface or rule','Grid (mm)','Cₗ','Cᴅ','Lift drift'],short)+"""
<small>Each short comparison uses transits 5–10 only. At high drift the difference may be a startup effect. These are sensitivity checks, not a grid-converged sequence. The earlier 29% shift estimate also used that short window. The longer estimate above supersedes it.</small>
<h2 id="refine">03 &nbsp; Grade the surface and the first layer separately</h2>
"""+picture('mesh','6 mm Cartesian cells and the actual graded mesh near the leading edge')+"""
<p>I generated a C-grid on the A07 design equation at y = 600 mm. This section has 213.3 mm nominal chord, 1.33° washout and Reynolds number about 198,000. The new 2D steady OpenFOAM cases use the same flow angle and speed as the aircraft. A local circular fit to the design gives a leading-edge radius of approximately 3.35 mm. That is 0.56 lattice spacings at 6 mm and 1.12 at 3 mm. The stored STL section is 210.6 mm wide and spans just 4.3 cell widths vertically at 6 mm. An attached laminar flat-plate estimate gives approximately 1.2 mm boundary-layer thickness at quarter chord. That scale is illustrative only on a cambered wing at incidence.</p>
"""+table(['Surface edge range (mm)','First layer (mm)','Cells','Cₗ','Cᴅ','Lift drift'],wm)+"""
<small>Four paired C-grids passed checkMesh. The first layer column gives maximum thickness normal to the surface, not centre distance. The last 50 SIMPLE iterations supply the means. Drift compares iterations 501–550 and 551–600. These steady iterations have no physical duration.</small>
<p>The finest mesh has a minimum edge of 0.107 mm, a first layer near 0.020 mm and a maximum reported y⁺ of 0.233. Switching only the momentum advection scheme on that mesh from upwind to linear upwind gave Cₗ = 0.823 and Cᴅ = 0.0211. Drag is particularly sensitive. Neither this section nor a CFD-to-CFD match certifies aircraft performance.</p>
<p>The two methods differ in turbulence treatment, wall reconstruction, geometry, domain, numerics and averaging. The order-of-magnitude change in wall resolution is important, but assigning all of the lift difference to mesh size would require a controlled convergence study with the same physics. Some cold-start and potential-flow initializations diverged and were excluded. The paired cases started from the stable coarser solution.</p>
<h2 id="transfer">04 &nbsp; Check conservation across grid levels</h2>
<p>The multilevel solver interpolates populations, takes two fine steps and restricts the result. It does not reconcile the integrated mass and momentum carried across each coarse face with the summed fine flux. I initialized a small vertical impulse in otherwise still fluid, used no body, and measured total volume-weighted vertical momentum before any signal could reach the outer sponge.</p>
"""+table(['Smooth pulse width','Uniform grid peak error','6 ↔ 3 mm peak error','After 8 coarse steps'],[['6 fine cells','&lt; 10⁻¹²%','5.02%','+3.10%'],['12 fine cells','&lt; 10⁻¹²%','1.64%','+0.36%']])+"""
<p>This failure is a reason to repair the transfer before adding more refinement levels. The pulse test has no lift-producing surface. Its error does not translate directly into a correction to aircraft lift.</p>
<h2 id="plan">05 &nbsp; Next validation run</h2>
"""+picture('zones','Proposed local tangent sizing over the right half of the aircraft')+"""
<ol><li><strong>Retain the ongoing Colab cases as diagnostics.</strong> Compare air3 against air2 at the same wall spacing. The fine run changes wall spacing, time step and interface placement together. Do not re-rank designs using those runs alone.</li>
<li><strong>Regenerate smooth external surfaces.</strong> Keep sharp trailing edges and curved junctions in the meshing input. Check chord, camber, thickness, enclosed volume and watertightness against the design before meshing. Use the supplied VTK sizing field as a starting proposal. The values describe target lengths on existing triangles.</li>
<li><strong>Build graded wall layers.</strong> Start around 0.1–0.25 mm along high-curvature edges and sharp features, 0.5–0.75 mm around tips and intersections, and 1–3 mm on gently curved spans. Set wall-normal distance independently for the selected closure. Check local y⁺, layer coverage, pressure gradients, transition sensitivity and the tip and propulsor wakes. Printer resolution alone cannot select a CFD grid.</li>
<li><strong>Validate one method at a time.</strong> Use a fitted-mesh wing and then a full A07 control. Require stability across three systematic grids, time-step and box changes before crediting a design gain. For the lattice path, first repair two-sided thin crossings and transfer fluxes. Repeat the pulse, half-cell, force-integral and adjacent-sample tests. Use matched incidence, then equal lift and trim for ranking.</li></ol>
<footer>Local CPU audit · Solver and live notebook unchanged · See the reproduction package for scripts, force histories, diagnostics and mesh inputs.</footer>
</article></body></html>"""
Path('Osprey-lift-audit.html').write_text(doc)
