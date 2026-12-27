import nbformat as nb,hashlib,base64,io,zipfile,textwrap
from pathlib import Path
title='Osprey-A07-Colab.ipynb'
cells=[]
def md(s):cells.append(nb.v4.new_markdown_cell(s.strip()))
def code(s,hidden=False):
 c=nb.v4.new_code_cell(s.strip())
 if hidden:c.metadata={'cellView':'form','jupyter':{'source_hidden':True}}
 cells.append(c)
md("""
# Osprey  /  A07 force calibration
**14 m/s · 8° · 1 simulated second per case · unpowered H-tail**

Choose **paired** for the next Colab run. It repeats the 8 mm case at the original timestep and then halves the timestep. Both record forces at every step. The notebook is self-contained and runs no design search.

1. Select a dedicated Colab GPU runtime with CuPy, such as an L4, G4 or H100. Use the Drive account from the previous experiment and keep at least 5 GB free. Save unrelated work first.
2. In the form below choose **paired** and enter the current **CU_PER_HOUR** shown by Colab. Leave the session allowance at 5 CU. Increase **SETUP_MINUTES** if connected for more than three minutes. **PRIOR_CU** is a floor for cumulative previous experiment spending. Increase it only if the displayed charges exceed the saved estimate.
3. Choose **Runtime → Run all** once. Authorize Drive. Use one session at a time. Paid modes request **disconnection and deletion of the hosted runtime** on exit. Verify that Colab actually released it.

**CPU options**  Use **preflight** to check the bundle without Drive, or **review** to plot completed runs from Drive. These modes do not automatically disconnect. Choose a CPU runtime for either.
""")
code("""
#@title 1  ·  Choose run and budget
import time
_start = time.monotonic()
MODE = "preflight" #@param ["preflight","paired","baseline","precision","mesh","review"]
CU_PER_HOUR = 0.0 #@param {type:"number"}
SESSION_CU = 5.0 #@param {type:"number"}
PRIOR_CU = 1.13 #@param {type:"number"}
SETUP_MINUTES = 3.0 #@param {type:"number"}
print('Selected', MODE)
""")
md("""
| Mode | Grid | Steps | Timestep | Field precision |
|---|---|---:|---:|---|
| **paired** | 8 mm | 31,819 then 63,638 | 31.428 then 15.714 µs | FP32 |
| baseline only | 8 mm | 31,819 | 31.428 µs | FP32 |
| precision | 8 mm | 63,638 | 15.714 µs | FP64 |
| mesh | 6 mm | 63,638 | 15.714 µs | FP32 |

**precision** and **mesh** are optional single-case checks after **paired**. They each compare against the half-timestep control. Allow 10 GB free Drive space for these modes. FP64 may be slow on an L4. Every mode sums wall forces into double-precision accumulators, keeps a separate record for each timestep and corrects pitch to the OpenFOAM reference.

**Spending**  The estimate includes a 20% rate allowance. The earlier 100 CU ledger, 5 CU reserve and stage allocations remain in effect. Paired and baseline draw from calibration, optional cases from resolution. The session ceiling resets on each launch. Colab bills real elapsed time, including idle time and mounting delays. The notebook cannot enforce a provider billing limit. Disconnect manually if needed.
""")
files=['engine.py','ledger.py','lbm.cu','a07_6.npz','a07_8.npz']
b=io.BytesIO()
with zipfile.ZipFile(b,'w') as z:
 for f in files:z.writestr(zipfile.ZipInfo(f),Path(f).read_bytes(),compress_type=zipfile.ZIP_DEFLATED)
encoded='\n'.join(textwrap.wrap(base64.b64encode(b.getvalue()).decode(),96))
code('''
#@title 2  ·  Verify and load the embedded geometry and solver
from pathlib import Path
import base64, hashlib, io, zipfile, tempfile, sys, importlib
_bundle = base64.b64decode("""
PAYLOAD
""")
if hashlib.sha256(_bundle).hexdigest() != "DIGEST":
    raise ValueError("Notebook payload changed. Reload the original notebook.")
_dir = Path(tempfile.mkdtemp(prefix="osprey-a07-"))
with zipfile.ZipFile(io.BytesIO(_bundle)) as z:
    for f in FILES:
        (_dir/f).write_bytes(z.read(f))
print("A07 inputs verified")
'''.replace('PAYLOAD',encoded).replace('DIGEST',hashlib.sha256(b.getvalue()).hexdigest()).replace('FILES',repr(files)),True)
code("""
#@title 3  ·  Run and monitor
def _run_osprey():
    old = {m:sys.modules.pop(m) for m in ('engine','ledger') if m in sys.modules}
    sys.path.insert(0,str(_dir))
    try:
        importlib.invalidate_caches()
        import engine
        engine.run(MODE, float(CU_PER_HOUR), float(PRIOR_CU),
                   float(SETUP_MINUTES), float(SESSION_CU), _start)
    finally:
        sys.path.remove(str(_dir))
        for m in ('engine','ledger'):
            sys.modules.pop(m,None)
        sys.modules.update(old)
_run_osprey()
""")
md("""
### Collect the results
Download **Osprey-A07-results.zip** from **My Drive → Osprey → Colab-100CU-v1 → A07-diagnostics-v2**. The ZIP contains the complete per-step CSV files and a JSON report, including budget estimates and the runtime details. The large flow checkpoints stay in Drive. If interrupted, select the same mode on a new runtime, update the CU rate and rerun. Completed cases are reused. Checkpoints rotate about every five minutes. A short interrupted case might restart from zero.

### Read the comparison
The code compares the means over (0.6, 0.8] and (0.8, 1.0] s. The drift limits are 5% of the mean for drag and lift and 0.02 for the pitch coefficient. The same limits flag disagreement between every-step and old stride-16 means. The report separately compares odd and even steps. The old rule includes the last step even when the last block is short.

The OpenFOAM comparison allows 25% drag, 20% lift and 0.06 in pitch. The paired consistency check also calls for changes below 10% in forces and 0.02 in pitch. These are diagnostic thresholds. Passing does not establish convergence or justify ranking subtle wing changes. The lattice Boltzmann calculation still uses a stair-stepped wall. Changing the timestep also changes the lattice speed and relaxation parameter.
""")
doc=nb.v4.new_notebook(cells=cells,metadata={'kernelspec':{'display_name':'Python 3','name':'python3','language':'python'},'colab':{'name':title,'provenance':[]}})
nb.validate(doc);nb.write(doc,title)
print(title,Path(title).stat().st_size,'bytes')
