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
    if '--force' in sys.argv:page.uncheck('#adaptive')
    page.click('#'+mode)
    page.locator("#save:enabled").wait_for(timeout=7200000)
    page.check('#late')
    page.screenshot(path=output+'.late.png',full_page=True)
    page.uncheck('#late')
    with page.expect_download() as download:page.click('#save')
    download.value.save_as(output)
    data=json.loads(Path(output).read_text())
    page.screenshot(path=output+'.png',full_page=True)
    print(data['status'],len(data['rows']),data.get('audit'))
    if 'projection' in data:
        assert data['projection']['hybrid']['conditions']==192
        page.click('[data-mix=four]')
        assert '206.2 conditions' in page.inner_text('#plan')
        page.click('[data-mix=five]')
        assert '200.0 conditions' in page.inner_text('#plan')
        page.fill('#count','16')
        assert '100.0 conditions' in page.inner_text('#plan')
    b.close()
    if data['status'] not in ['SAMPLE_OK','SCREEN_PASS']:raise RuntimeError(data.get('reason'))
