from playwright.sync_api import sync_playwright
from pathlib import Path
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox','--enable-unsafe-swiftshader'])
 p=b.new_page(viewport={'width':1440,'height':950})
 p.on('pageerror',lambda e:print(e,flush=True))
 p.set_content(Path('Osprey-A07.html').read_text(),timeout=120000)
 for i,label in enumerate(['Aircraft','Wing root','Wingtip','Pod released','Open bay','Skeleton','Front','Side','Top','Roof underside']):
  if i==6:p.get_by_text("Aircraft",exact=True).last.click()
  p.get_by_text(label,exact=True).last.click()
  p.screenshot(path=str(i)+'.png')
 b.close()
