from playwright.sync_api import sync_playwright
from pathlib import Path
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
    t=b.new_page(viewport={'width':1100,'height':820});errors=[]
    t.on('pageerror',lambda err:errors.append(str(err)))
    t.set_content(Path('Osprey-lift-audit.html').read_text())
    assert t.evaluate('Array.from(document.images).every(i=>i.complete && i.naturalWidth>0)')
    print(t.locator('#numbers').text_content())
    t.select_option('#station','871');t.select_option('#step','3');t.select_option('#where','Trailing edge')
    print(t.locator('#numbers').text_content())
    t.locator('.explore').screenshot(path='/tmp/inter53.png')
    assert not errors,errors
    t.set_viewport_size({'width':390,'height':820})
    assert t.evaluate('document.documentElement.scrollWidth<=window.innerWidth')
    b.close()
