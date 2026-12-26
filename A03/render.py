from playwright.sync_api import sync_playwright
from pathlib import Path
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox','--enable-unsafe-swiftshader'])
 p=b.new_page(viewport={'width':1400,'height':1000})
 p.on('pageerror',lambda e:print(e))
 p.set_content(Path("A03.html").read_text())
 for name in ['Aircraft','Detached','Skeleton','Top access','Wiring','Dock','Tail','H-tail']:
  p.get_by_text(name,exact=True).click()
  p.screenshot(path=name+'.png')
 b.close()
