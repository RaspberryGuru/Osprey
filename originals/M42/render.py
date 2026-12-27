from playwright.sync_api import sync_playwright
from pathlib import Path
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox','--enable-unsafe-swiftshader'])
 p=b.new_page(viewport={'width':1420,'height':970})
 p.on('pageerror',lambda e:print('error',e))
 p.set_content(Path('Osprey.html').read_text(),timeout=120000)
 print(p.locator('option').all_text_contents())
 p.screenshot(path='Tip.png',timeout=90000)
 p.select_option('#airframe',index=0)
 p.evaluate('setView(-.92,-.36)')
 p.screenshot(path='Under.png',timeout=90000)
 p.get_by_text('Shape / Cp',exact=True).click()
 p.screenshot(path='Pressure.png',timeout=90000)
 b.close()
