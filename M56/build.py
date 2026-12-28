"""Rebuild with Python and nbformat from this folder in Osprey."""
import nbformat as nb, gzip, base64
from pathlib import Path
def source(s): return Path(s).read_text().rstrip()
def cell(src):
    compile(src,'m56','exec')
    return nb.v4.new_code_cell(src)
three=Path('../originals/A07')
vendor=(three/'three.js').read_bytes()+b'\n/*'+(three/'THREE-LICENSE.txt').read_bytes()+b'*/\n'
embedded="VIEW="+repr(source('view.html'))+"\nTHREE="+repr(base64.b64encode(gzip.compress(vendor,mtime=0)).decode())
n=nb.v4.new_notebook(metadata={'kernelspec':dict(name='python3',display_name='Python 3'),'colab':{'name':'Osprey-M56.ipynb','provenance':[]}})
n.cells=[nb.v4.new_markdown_cell(source('intro.md')),cell(source('config.py')),
         cell("#@title 2 · Verify the OpenFOAM build\n"+source('setup.py')+"\n"+source('foam.py')),
         cell("#@title 3 · Load geometry, search and reports\n"+'\n'.join(source(s+'.py') for s in ['fixture','geometry','solver','search','campaign','report'])+'\n'+embedded+'\nprint("M5.6 ready", MODE)'),
         cell(source('run.py')),nb.v4.new_markdown_cell(source('README.md'))]
for j,c in enumerate(n.cells):
    c.id='osprey56-0'+str(j);c.metadata['id']=c.id
    if c.cell_type=='code':c.metadata['cellView']='form'
p=Path('Osprey-M56.ipynb')
nb.write(n,p)
nb.validate(nb.read(p,4))
print(p,p.stat().st_size)
