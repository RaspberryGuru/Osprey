from split import *
import base64
def picture(name):return 'data:image/png;base64,'+base64.b64encode(Path(name+'.png').read_bytes()).decode()
def tbl(head,rows):
 return '<div class="scroll"><table><tr>'+''.join(f'<th>{h}</th>' for h in head)+'</tr>'+''.join('<tr>'+''.join(f'<td>{c}</td>' for c in r)+'</tr>' for r in rows)+'</table></div>'
def page():
 cases=['angle0','angle1','angle2','native6','incidence','cambered','balance','flat','curve']
 data={c:distribution(c) for c in cases}
 save(list(data.values()),'cruise.csv')
 names=['Original · 0°','Original · 1°','Original · 2°','Original · 8°','Wing +6°','Camber +2%','Wing +7.5°','Incidence pair','Cambered pair']
 control=['Original at 0°','Original at 2°','Original at 8°','Cambered pair at 2°']
 imgs=['A07-zero','angle2','native6','curve']
 doc="""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Osprey A07 | Cruise attitude</title><style>
 *{box-sizing:border-box}body{margin:0;color:#163349;background:#e8eff2;font:16px/1.55 system-ui,sans-serif}main{max-width:1100px;background:white;margin:0 auto;padding:4vw;min-height:100vh;border-top:7px solid teal}h1{letter-spacing:-1px;font-size:clamp(30px,4vw,45px);line-height:1.1;margin:10px 0 20px}h2{font-size:23px;margin:32px 0 10px}small{color:teal;letter-spacing:.09em;font-weight:bold}button{border:1px solid #bdd2db;background:white;color:#163349;padding:10px 14px;margin:0 5px 6px 0;border-radius:5px;cursor:pointer;font-size:15px}button.active{background:#16465b;color:white}img{width:100%}.scroll{overflow:auto}table{border-collapse:collapse;width:100%;white-space:nowrap;font-size:14px;font-variant-numeric:tabular-nums}th,td{padding:7px 10px;text-align:right;border-bottom:1px solid #dae6ea}th{background:#e7f0f4}td:first-child,th:first-child{text-align:left}tr:last-child{background:#e2f7f1;font-weight:bold}aside{padding:18px 22px;background:#fff3df;border-left:4px solid #c68144}p{max-width:91ch}.cards{display:grid;grid-template-columns:repeat(3,1fr);gap:10px}.cards>div{padding:14px;background:#e5f3f4;color:#0e4651}.cards b{display:block;font-size:clamp(18px,2.5vw,29px)}@media(max-width:550px){.cards{grid-template-columns:1fr}} </style></head><body><main><small>OSPREY / M5.5 &nbsp; • &nbsp; EXPLORATORY CFD</small><h1>Can A07 cruise with the fuselage at 2°?</h1>
 <p>At 14 m/s, the original airframe generates only 13.60 N at 2°. Adding wing incidence, camber and a stabilizer adjustment brings the screening estimate close to the 37.33 N comparison load.</p>
 <div class="cards"><div>Cambered pair<b>37.48 N lift</b></div><div>Estimated drag<b>8.24 N</b></div><div>Pitch coefficient<b>−0.0005</b></div></div>
 <p>The 2° target applies to the fuselage reference line. The wing still works at a higher angle relative to the freestream. Incidence sets the angle between the local chord and fuselage. The effective section angle also depends on twist and downwash. Level flight can have a positive angle of attack.</p>
 <aside><b>Screening result only.</b> All numbers here use one 338,522-cell half-grid, one speed and symmetric, unpowered flow. The coefficient is about the existing model reference. Flight trim depends on actual CG, propulsion and control setting. Finer-grid comparisons are reported separately.</aside>
 <h2>Pressure and net force</h2><p>Switch between cases. White means zero. Read the right panel for net pressure lift. Upper and lower surface colours alone give only the local gauge pressure.</p>"""
 doc+=''.join(f'<button onclick="pick({i})" class="{"active" if i==3 else ""}">{k}</button>' for i,k in enumerate(control))
 doc+=''.join(f'<img alt="{k} pressure map" src="{picture(imgs[i])}" {"hidden" if i!=3 else ""}>' for i,k in enumerate(control))
 doc+="""<script>function pick(n){document.querySelectorAll("img").forEach((i,k)=>i.hidden=k!==n);document.querySelectorAll("button").forEach((b,k)=>b.classList.toggle("active",k===n))}</script>
 <h2>Lift, drag and pitch on the same mesh</h2><p>All variants use a 2° fuselage angle. The last column is the signed lift contribution of faces above freestream pressure divided by total pressure lift. This includes both upward and downward contributions. The reference pressure is the outlet gauge zero.</p>"""
 doc+=tbl(['Case','Lift N','Drag N','L/D','Pitch Cₘ','Positive share'],[[n,f"{r['lift_N']:.2f}",f"{r['drag_N']:.2f}",f"{r['LD']:.2f}",f"{r['Cm']:+.4f}",f"{100*r['net_positive_fraction']:.1f}%"] for n,r in zip(names,data.values())])
 doc+="""<p>Forces and moment are means over the last 20 steady iterations. Pressure contributions come from the final saved field. The same incident flow magnitude, density, moment reference, area and first-order momentum scheme apply to all rows. Each angle uses its own rotated lift and drag axes.</p>
 <h2>Changes relative to A07</h2>"""
 doc+=tbl(['Variant','Added wing incidence','Added camber','Added tail incidence'],list(zip(names[4:],['6°','4.5°','7.5°','7.5°','5.99°'],['0','2%','0','0','2.5%'],['0','0','3°','5.35°','3.42°'])))
 doc+="""<p>I used the first four 2° cases to fit a local linear relationship between lift, moment and three shape parameters. I then solved for the two combinations targeting 37.33 N lift and zero pitch moment and ran both through CFD.</p>
 <p>The geometry experiments shear the existing CFD mesh vertically about x = 65 mm for the wing and x = 775 mm for the horizontal tail. The wing adjustment blends from 35 to 215 mm span and is tapered outside the wing. Added camber shifts both skins by a sine-squared distribution, expressed as a fraction of local nominal chord. The tail adjustment tapers towards the fins. The deformation can affect adjoining hardware and pressure loading. A CAD rebuild would need to restore rigid mounts, clearance and spar geometry.</p>
 <p>Pressure recovery towards the trailing edge is typical. The air that splits at the nose need not take the same time along both sides. A tail with modest lift can balance a substantial pitching moment. Maximize efficiency at matched lift and trim, with a stall margin and control reserve, before choosing the pressure split.</p></main></body></html>"""
 Path('A07-cruise.html').write_text(doc)
if __name__=='__main__':page()
