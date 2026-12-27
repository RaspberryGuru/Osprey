from playwright.sync_api import sync_playwright
from pathlib import Path
errors=[]
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox','--enable-unsafe-swiftshader'])
 p=b.new_page(viewport={'width':1480,'height':920})
 p.on('pageerror',lambda e:errors.append(str(e)))
 p.set_content(Path('CFD.html').read_text(),timeout=180000)
 opts=p.locator('option').all_text_contents()
 print(opts)
 assert len(opts)==18
 p.screenshot(path='A07-Cp.png')
 p.get_by_text('Roots',exact=True).click()
 p.locator('#swap').click()
 assert p.locator('#caseinfo').inner_text().startswith('R50')
 p.screenshot(path='R50-Cp.png')
 p.select_option('#airframe',index=4)
 p.get_by_text('Shape / Cp',exact=True).click()
 p.get_by_text('Mesh',exact=True).click()
 assert p.locator('h1').inner_text()=='Shape comparison'
 assert not errors,errors
 b.close()
