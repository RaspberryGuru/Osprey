from pathlib import Path
import nbformat as nb
def src(name):return Path(name).read_text().strip()
def code(s):
    compile(s,'M57','exec')
    return nb.v4.new_code_cell(s,metadata={'cellView':'form'})
n=nb.v4.new_notebook(metadata={'kernelspec':dict(name='python3',display_name='Python 3'),
        'colab':{'name':'Osprey-Vela-GPU.ipynb','provenance':[]},'accelerator':'GPU'})
n.cells=[nb.v4.new_markdown_cell(src('intro.md')),code(src('config.py')),
 code("#@title 2 · Select matching M5.6 records\n"+src('data.py')+"""
refs,source=select()
plan=make_plan(refs)
print(source)
print("Candidate",plan[1]['id'][:7],plan[1]['v'])
print("A07 N6 at 2° · CPU reference [D, L, Cm]",plan[0]['ref'])
"""),
 code("#@title 3 · Load VelaCFD runner and numerical checks\n"+'\n'.join(src(p+'.py') for p in ['progress','runtime','mesh','compare','run'])+'\nprint("Ready for",TEST_SIZE)'),
 code("#@title 4 · Prepare CUDA, verify FP64 and run the comparison\nresult = benchmark(plan,source)"),
 nb.v4.new_markdown_cell(src('README.md'))]
for j,c in enumerate(n.cells):
    c.id='osprey-vela-'+str(j)
    c.metadata['id']=c.id
p=Path('Osprey-Vela-GPU.ipynb')
nb.write(n,p)
nb.validate(nb.read(p,4))
print('Notebook validated',p.stat().st_size)
