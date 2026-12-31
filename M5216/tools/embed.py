"""Build a self-contained offline benchmark viewer with both Linux reports."""
from pathlib import Path
import json
here=Path(__file__).resolve().parents[1]
raw=(here/'report.html').read_text(encoding='utf-8')
snapshots=[]
for step in (240,245):
    r=json.loads((here/f'evidence/validated-{step}.json').read_text())
    assert r['status']=='PASS' and r['step']==step and r['refs']==r['cells']==446280
    snapshots.append(r)
insert="""<div id="examples"><span>Linux reference runs &nbsp;</span>
<button id="a" type="button">Step 240</button>
<button id="b" type="button">Step 245</button></div>"""
js="""
const examples=EXAMPLES;
function showExample(i){
 ++token;
 el('filename').textContent='Bundled Linux run · step '+examples[i].step+' · drop your Mac result here';
 el('error').textContent='';
 render(examples[i]);
 el('output').hidden=false;
}
el('a').onclick=()=>showExample(0);
el('b').onclick=()=>showExample(1);
showExample(0);
""".replace('EXAMPLES',json.dumps(snapshots,allow_nan=False,separators=(',',':')).replace('<',r'\u003c'))
assert raw.count('<div id="drop">')==1 and raw.count('</script>')==1
result=raw.replace('<div id="drop">',insert+'\n<div id="drop">').replace('</script>',js+'</script>')
(here/'results.html').write_text(result,encoding='utf-8')
