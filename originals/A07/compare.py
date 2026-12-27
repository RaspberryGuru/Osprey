from pathlib import Path
import base64,json
from playwright.sync_api import sync_playwright
def section(file):
    data=json.loads(Path(file).read_text())
    svg='<svg viewBox="-250 12 500 195" width="100%"><rect x="-250" y="49" width="500" height="14" fill="#223e52"/>'
    for k,color in [('roof','#08868a'),('shell','#376493'),('bay','#de6937')]:
        for curve in data[k]:
            points=' '.join(f'{y},{-z}' for y,z in curve)
            svg+=f'<polyline points="{points}" stroke="{color}" stroke-width="1.3" fill="none"/>'
    return svg+'</svg>'
with sync_playwright() as pw:
    b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox','--enable-unsafe-swiftshader'])
    p=b.new_page(viewport={'width':870,'height':490})
    p.set_content(Path('Osprey-A07.html').read_text(),timeout=120000)
    p.evaluate("""()=>{mode=1;reset();a=-2.61;e=-.38;span=1060;center.set(-20,0,-106);
    for(const o of objs)if(!['shell','roof','skin'].includes(o.group))o.visible=false;
    draw()}""")
    p.add_style_tag(content='header,aside,footer{display:none} nav{opacity:0}')
    def capture():
        return 'data:image/png;base64,'+base64.b64encode(p.screenshot()).decode()
    new=capture()
    p.locator('#compare').click()
    assert p.locator('#rev').inner_text()=='A06'
    old=capture()
    p.locator('#compare').click()
    assert p.locator('#rev').inner_text()=='A07'
    assert p.evaluate("objs.filter(o=>o.ref&&o.visible).length")==0
    p.evaluate("mode=3;reset();$('move').value=150;$('move').oninput()")
    for rev in ('A06','A07'):
        p.locator('#compare').click()
        assert p.evaluate("objs.filter(o=>o.group==='shell'&&o.visible&&o.position.z===-150).length")==1
        assert p.evaluate("objs.filter(o=>o.group==='roof'&&o.visible&&o.position.z===0).length")==1
    d=b.new_page(viewport={'width':1820,'height':1130})
    d.set_content("""<!doctype html><meta charset="utf-8"><style>
    body{margin:0;background:#edf3f7;color:#19384b;font:24px system-ui;padding:28px}
    header,footer{display:flex;justify-content:space-between;align-items:center}
    header{margin:0 4px 23px;font-weight:600}
    main{display:grid;grid-template-columns:870px 870px;gap:24px}
    article{border-radius:15px;overflow:hidden;background:white}
    h2{font-size:30px;margin:19px 30px} span{color:#087a80;margin-right:20px}
    img{display:block}footer{font-size:22px;padding:22px 4px 0}
    </style><header><div>OSPREY &nbsp; / &nbsp; WING ROOTS</div><div>Underside view &nbsp; · &nbsp; Main spar section below</div></header><main>"""+
    f'<article><h2><span>A06</span>Shallow roots</h2><img src="{old}">{section("reference-section.json")}</article>'+
    f'<article><h2><span>A07</span>H60 curvature and integrated roof</h2><img src="{new}">{section("profiles.json")}</article>'+
    """</main><footer><div><span>● Wing and roof</span><span style="color:#376493">● Removable pod</span><span style="color:#de6937">● Flight controller</span>● Main spar</div><div>Same scale across revisions &nbsp; / &nbsp; X = 74 mm</div></footer>""")
    d.screenshot(path='Comparison.png')
    b.close()
