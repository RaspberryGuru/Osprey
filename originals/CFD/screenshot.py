from playwright.sync_api import sync_playwright
from pathlib import Path
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox','--enable-unsafe-swiftshader'])
 p=b.new_page(viewport={'width':1380,'height':950})
 p.on('pageerror',lambda e:print('error',e))
 p.set_content(Path('pressure.html').read_text(),timeout=90000)
 print(p.locator('option').all_text_contents())
 if p.locator('option').count()>1:p.select_option('#airframe','BV24')
 p.screenshot(path='pressure.png')
 p.get_by_text('Belly',exact=True).click()
 p.screenshot(path='underside.png')
 b.close()
