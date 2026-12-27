from playwright.sync_api import sync_playwright
from pathlib import Path
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox','--disable-dev-shm-usage'])
 page=b.new_page(viewport={'width':1024,'height':840})
 page.set_content(Path('A07-cruise.html').read_text(),timeout=90000)
 for idx,bt in enumerate(page.locator('button').all()):
    bt.click()
    assert page.locator('img:visible').count()==1
    assert page.locator('img').nth(idx).is_visible()
    assert page.locator('img:visible').evaluate('i=>i.naturalWidth')>1000
    print(bt.inner_text(),'ok')
 page.screenshot(path='review.png')
 b.close()
