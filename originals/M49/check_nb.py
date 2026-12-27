import nbformat as nb
from nbclient import NotebookClient
doc=nb.read('Osprey-100CU.ipynb',as_version=4)
nb.validate(doc)
for c in doc.cells:
 if c.cell_type=='code':compile(c.source,'notebook','exec')
NotebookClient(doc,timeout=240,kernel_name='python3',allow_errors=False).execute()
for c in doc.cells:
 for line in c.get('outputs',[]): print(line.get('text',''))
assert 'CPU preflight complete' in str(doc.cells[-1].outputs)
