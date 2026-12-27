import nbformat as nb,hashlib,base64,io,zipfile,textwrap
from pathlib import Path
title='Osprey-Open-Air-FP64.ipynb'
files=['air.cu','air2_start.csv','fine_start.csv','controls.json','surface.npz','flow.py','cases.py','grid.py','record.py','launch.py','ledger.py','mapview.py']
modules=[f[:-3] for f in files if f.endswith('.py')]
b=io.BytesIO()
with zipfile.ZipFile(b,'w') as z:
 for f in files:z.writestr(zipfile.ZipInfo(f),Path(f).read_bytes(),compress_type=zipfile.ZIP_DEFLATED)
data=base64.b64encode(b.getvalue()).decode()
cells=[]
def md(s):cells.append(nb.v4.new_markdown_cell(s.strip()))
def code(s,hidden=False):
 c=nb.v4.new_code_cell(s.strip())
 if hidden:c.metadata={'cellView':'form','jupyter':{'source_hidden':True}}
 cells.append(c)
md("""
# Osprey  /  Open-air validation · v2
**A07 · 14 m/s · 8° · 1 simulated second per case · FP64 throughout**

The goal is to decide whether the solver can support an unattended geometry search. It runs a finite validation sequence without launching the search. Aircraft, solver and reference data are embedded.

**Disconnected in Step 3 of v1?** On a CPU runtime, select **diagnose** below and run all. Approve the same Drive account. This reads the last saved error, ledger and results without starting CFD. Some failures occur before the error can be saved.

1. Select a dedicated **G4** or compatible NVIDIA runtime. Use the same Google Drive account as the earlier tests. Allow **12 GB free on Drive**, including space for checkpoint rotation. Use one session at a time.
2. Choose **test** below and enter the **current CU/h rate** shown in Colab. Keep the 10 CU session ceiling or adjust it independently. Check prior spending and increase setup minutes if already connected for more than three minutes.
3. Select **Runtime → Run all**. Approve the Drive mount. The default **AUTO_DISCONNECT** releases the runtime after a normal finish. Clear it to inspect results in the active runtime. The estimated CU cutoff during execution still requests release. Save unrelated work first.

**If a step fails or you interrupt it**, copy the error, then choose **Runtime → Disconnect and delete runtime**. The notebook leaves the session open for diagnosis. Colab can bill for idle time, including time spent waiting for Drive access. Verify release.

**CPU options**  The default **preflight** builds all four grids and runs a free-stream check without Drive. **review** reads completed results and plots the forces. Choose a CPU runtime for these modes. They do not disconnect automatically.
""")
code("""
#@title 1 · Select the validation mode
import time
_osprey_start = time.monotonic()
MODE = "preflight" #@param ["preflight","diagnose","test","domain","fine","review"]
CU_PER_HOUR = 0.0 #@param {type:"number"}
SESSION_CU = 10.0 #@param {type:"number"}
PRIOR_CU = 6.25 #@param {type:"number"}
SETUP_MINUTES = 3.0 #@param {type:"number"}
AUTO_DISCONNECT = True #@param {type:"boolean"}
print('Mode', MODE)
if MODE in ('test','domain','fine'):
    if not (float(CU_PER_HOUR)>0):
        raise ValueError('Set CU_PER_HOUR to the rate displayed by Colab, then rerun all. Release any idle GPU manually.')
    print('Automatic release on normal completion', AUTO_DISCONNECT)
""")
md("""
### Test sequence
| Case | Aircraft | Full domain in metres, length × spanwise width × height | Finest spacing | Samples |
|---|---|---|---:|---:|
| air2 | A07 | 6.432 × 6.240 × 3.264 | 6 mm | 44,000 |
| air3 | A07 | 9.648 × 9.360 × 4.896 | 6 mm | 44,000 |
| fine | A07 | 6.432 × 6.240 × 3.264 | 3 mm | 88,000 |
| control | C2 at 7.9814° | 6.432 × 6.240 × 3.264 | 3 mm | 88,000 |

**test** runs all three A07 cases. It only spends on the C2 control if A07 clears the checks. **domain** runs the first two cases. **fine** isolates the 3 mm A07 case. Choose **test** again to finish the sequence using completed cases.

The outer boundary supplies freestream populations with a damping layer. Zero sideslip permits a half-domain. The nested grids exchange flow in both directions and halve the timestep at each finer level. The 3 mm case replaces the near-body update with local grids covering the roots, tips, pod, motors, booms and tail. It tests combined spatial and temporal refinement. All cases use the same unpowered geometry assumptions as the earlier controls.

**Budget**  CU_PER_HOUR must reflect billing. SESSION_CU limits this session's estimate. PRIOR_CU is the cumulative prior spending floor, initially 6.25 CU to account for the earlier rate entry. Adjust it to the actual experiment total if known. The original 100 CU budget, 5 CU reserve and 20 CU resolution allocation apply across launches. The estimate includes a 20% allowance. Colab may continue to charge for idle time, delayed shutdowns or lost connections.
""")
for i in range(0,len(data),360000):
 chunk='\n'.join(textwrap.wrap(data[i:i+360000],width=110))
 code('#@title 2 · Embedded geometry and solver  ·  '+str(i//360000+1)+'\n'+('_osprey_data = []\n' if not i else '')+'_osprey_data.append("""\n'+chunk+'\n""")',True)
code('''
#@title 3 · Verify inputs and run
from pathlib import Path
import base64, hashlib, io, zipfile, tempfile, sys, importlib
def _run_osprey():
    payload=base64.b64decode(''.join(_osprey_data))
    if hashlib.sha256(payload).hexdigest() != "DIGEST":
        raise ValueError("Embedded files changed. Restore the original notebook.")
    names=MODULES
    with tempfile.TemporaryDirectory(prefix='osprey-air-') as work:
        with zipfile.ZipFile(io.BytesIO(payload)) as z:
            for f in FILESET:
                (Path(work)/f).write_bytes(z.read(f))
        prior={m:sys.modules.pop(m) for m in names if m in sys.modules}
        sys.path.insert(0,work)
        try:
            importlib.invalidate_caches()
            import launch
            launch.run(MODE,float(CU_PER_HOUR),float(PRIOR_CU),float(SETUP_MINUTES),float(SESSION_CU),_osprey_start,auto_disconnect=AUTO_DISCONNECT)
            if MODE=='preflight':
                import mapview
                mapview.show()
        finally:
            sys.path.remove(work)
            for m in names:sys.modules.pop(m,None)
            sys.modules.update(prior)
_run_osprey()
'''.replace('DIGEST',hashlib.sha256(b.getvalue()).hexdigest()).replace('MODULES',repr(modules)).replace('FILESET',repr(files)))
md("""
### Collect the results
Download **Osprey-open-air-results.zip** in **My Drive → Osprey → Colab-100CU-v1 → Open-air-FP64-v1**. The archive contains a report and one CSV per completed case. Leave the original budget ledger, result files and checkpoint folders together. On an interruption, reconnect to the same account, enter the current rate and rerun with the same mode. The notebook reuses finished cases and checks the two most recent saved field states. A hard disconnect may lose work since the last snapshot. Check **last_error.json** after an error. A browser disconnect can leave a runtime alive.

### Decision
**HOLD** means a case is missing or a check failed. The notebook checks every-step forces, drift between the last two 0.2 s windows, alternating samples, OpenFOAM reference agreement, domain and refinement sensitivity, and a known wing perturbation. For drag it requires both domain and local refinement changes below 2% and checks the spread of eight 50 ms block means. Review the full report before proceeding.

**CONDITIONAL** permits consideration of coarse screening above the measured drag guard. An equal-lift, trimmed comparison is still required to credit a design gain. This test counts zero design iterations. A later unattended search would stop after two consecutive eligible improvements below 2%, once numerical sensitivity is controlled. Budget cutoff, runtime loss and timeout are interruptions rather than evidence of convergence.
""")
doc=nb.v4.new_notebook(cells=cells,metadata={'kernelspec':{'display_name':'Python 3','name':'python3','language':'python'},'colab':{'name':title,'provenance':[]}})
doc.metadata.colab.name='Osprey-Open-Air-FP64-v2.ipynb'
nb.validate(doc)
nb.write(doc,title)
nb.write(doc,doc.metadata.colab.name)
print(title,Path(title).stat().st_size,'bytes')
