from playwright.sync_api import sync_playwright
from pathlib import Path
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox','--enable-unsafe-swiftshader'])
 p=b.new_page(viewport={'width':1400,'height':1000})
 p.on('pageerror',lambda e:print(e))
 p.set_content(Path("A04.html").read_text())
 for t in [45,0,90]:
  p.locator('#tilt').fill(str(t))
  assert p.locator('#angle').inner_text()==str(t)
  p.screenshot(path=f'Camera{t}.png')
 b.close()
