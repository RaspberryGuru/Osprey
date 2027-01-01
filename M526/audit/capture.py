"""Developer-only binary capture from an isolated local Chromium run. Excludes native tests and records no benchmark timings."""
import sys,base64
from pathlib import Path
from playwright.sync_api import sync_playwright
out=Path(sys.argv[2])
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--enable-unsafe-webgpu','--use-angle=swiftshader','--enable-features=Vulkan','--disable-dev-shm-usage'])
    page=b.new_page()
    page.on('console',lambda m:print(m.text[:300],flush=True))
    page.goto(sys.argv[1])
    page.locator('#quick:enabled').wait_for()
    page.evaluate("""() => {
        window.captured=[];
        const solve=Lane.prototype.solve;
        Lane.prototype.solve=async function(...args){
            const run=await solve.apply(this,args);
            captured.push(run.field);
            return run;
        };
    }""")
    page.click('#quick')
    page.locator('#save:enabled').wait_for(timeout=600000)
    assert page.evaluate("result.status==='PASS' && captured.length===4")
    for i,key in enumerate(['foam','off']):
        binary=page.evaluate("""i=>{
          const data=new Uint8Array(captured[i].buffer);
          let s='';
          for(let j=0;j<data.length;j+=32768)s+=String.fromCharCode(...data.subarray(j,j+32768));
          return btoa(s);
        }""",i)
        (out/(key+'.fp32')).write_bytes(base64.b64decode(binary))
    b.close()
