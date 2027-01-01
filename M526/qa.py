"""Linux software-adapter verification only. Use the local URL printed by run.sh."""
from playwright.sync_api import sync_playwright
import sys,json
from pathlib import Path
url,output=sys.argv[1:3]
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--enable-unsafe-webgpu','--use-angle=swiftshader','--enable-features=Vulkan','--disable-dev-shm-usage'])
    page=b.new_page(accept_downloads=True)
    page.on('console',lambda m:print(m.text[:450],flush=True))
    page.on('pageerror',lambda e:print(e,flush=True))
    page.goto(url)
    mode='full' if '--full' in sys.argv else 'quick'
    page.click('#'+mode)
    page.locator("#save:enabled").wait_for(timeout=1200000)
    with page.expect_download() as download:page.click('#save')
    download.value.save_as(output)
    data=json.loads(Path(output).read_text())
    page.screenshot(path=output+'.png',full_page=True)
    print(data['status'],len(data['rows']),data.get('checks'))
    b.close()
    if data['status']!='PASS':raise RuntimeError(data.get('reason'))
