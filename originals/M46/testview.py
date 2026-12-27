from playwright.sync_api import sync_playwright
from pathlib import Path
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox','--enable-unsafe-swiftshader'])
 p=b.new_page(viewport={'width':1380,'height':920})
 p.on('pageerror',lambda e:print('Error',e))
 p.set_content(Path('CFD.html').read_text(),timeout=120000)
 print(p.locator('option').all_text_contents())
 p.screenshot(path='A06.png')
 p.select_option('#airframe',index=1)
 p.screenshot(path='A05.png')
 p.get_by_text('Shape / Cp',exact=True).click()
 p.screenshot(path='Shape.png')
 b.close()
