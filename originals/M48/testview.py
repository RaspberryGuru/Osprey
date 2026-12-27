from playwright.sync_api import sync_playwright
from pathlib import Path
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox','--enable-unsafe-swiftshader'])
 p=b.new_page(viewport={'width':1440,'height':900})
 errors=[]
 p.on('pageerror',lambda e:errors.append(str(e)))
 p.set_content(Path('Osprey-G1.html').read_text(),timeout=120000)
 p.screenshot(path='Pressure.png')
 def btn(label):p.get_by_role('button',name=label,exact=True).click()
 for n in ['C2','C3','A07','C1']:
  btn(n)
  assert p.locator('#title').inner_text().startswith(n)
 btn('Outer wing');btn('Wing movement')
 p.screenshot(path='Shift.png')
 btn('Δ pressure');btn('Mesh');btn('C3')
 assert 'Pressure change' in p.locator('#title').inner_text()
 assert not errors,errors
 print('Controls and all 4 cases loaded.')
 b.close()
