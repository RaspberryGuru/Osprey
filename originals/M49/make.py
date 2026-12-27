import nbformat as nb
import base64,io,hashlib,zipfile,json,textwrap
from pathlib import Path as P
assets=['controls.json','surface.npz','generation2.csv']+[f'polar{r}.dat' for r in (170000,210000,250000)]
sources=['wing.py','mesh.py','lbm.cu','ledger.py','pilot.py','review.py','cpu_check.py','tests.py','launch.py']
cells=[]
def md(s):cells.append(nb.v4.new_markdown_cell(textwrap.dedent(s).strip()))
def code(s,hide=False):
 c=nb.v4.new_code_cell(textwrap.dedent(s).strip())
 if hide:c.metadata={'cellView':'form','jupyter':{'source_hidden':True}}
 cells.append(c)
md("""
# Osprey · Calibration review and 100 CU GPU pilot

**Review an existing calibration first.** Select a CPU runtime and **audit** in cell 1. Run all and approve Drive with the account that ran the L4. The review reads both original calibration files, reports the failed windows and checks agreement with OpenFOAM. It launches no simulations and changes no result files or budget entries. A failed calibration blocks search even if resolution diagnostics are available.

**Moment correction.** All comparisons now translate each recorded moment to the OpenFOAM reference point (0.079, 0, −0.052) m. The raw kernel, checkpoints and done.json still use z = 0 for compatibility. Lift and drag are unchanged. The old review.html stays as originally written during read-only review.

**One stage per run.** The default CPU preflight costs no GPU time when run on a CPU runtime. The aircraft mesh, airfoil polars, control forces, 4,096 generation-two candidates and solver are included below. No repository login or separate upload is needed.

1. For a local check, leave **preflight** selected and use **Runtime → Run all** on a CPU. This checks inputs, shared equations, budget and restart logic. It produces no GPU results.
2. For the first paid test, select **calibration**, connect an available **G4, L4, H100 or other compatible NVIDIA GPU** in a dedicated Colab runtime and enter the current **CU per hour** from Colab's Resources panel. Allow for time already spent connected. Set the prior experiment spend if reconnecting and Colab shows more than the ledger. Run all once and approve the Drive mount.
3. Watch the first status lines. The GPU stage requests **disconnect and deletion of the runtime** on completion, budget pause or solver error. Save unrelated work first. Verify it actually disconnected. Use **Runtime → Disconnect and delete runtime** if needed, especially after a setup error or browser interruption.
4. Open **My Drive → Osprey → Colab-100CU-v1 → review.html** by downloading it to your browser. Keep the folder intact. You can resume on another compatible GPU. Enter the new CU/hour rate each time. Use the same stage after an interruption. Check the results before selecting a later stage.

**Switching GPUs**   The original budget folder, simulation settings and checkpoint identifiers are preserved. Select the same stage to resume. The initial calibration requires about 3.6 GB free GPU memory. The later 6 mm and 5 mm grids require about 7.1 GB and 11.2 GB respectively. Case durations differ by GPU.

**Cost warning**   This is an elapsed-time estimate. It cannot enforce a Google billing limit. Enter the displayed rate rounded up, recheck the balance, use only one runtime, and release it if the rate changes. Leaving a GPU attached before or after the notebook runs can still cost units.
""")
code('''
#@title 1 · Select the stage and set the budget inputs
import time
OSPREY_START = time.monotonic()
STAGE = "preflight" #@param ["preflight","audit","calibration","resolution","search","validation"]
CU_PER_HOUR = 0.0 #@param {type:"number"}
PRIOR_CU = 0.0 #@param {type:"number"}
SETUP_MINUTES = 3.0 #@param {type:"number"}
# PRIOR_CU is a floor for earlier sessions in THIS experiment, not your account balance.
# SETUP_MINUTES includes time on the current GPU before running this cell. Use at least 3.
print('Requested stage',STAGE)
''')
md("""
### Experiment plan
| Stage | CU allocation | Runs |
|---|---:|---|
| Calibration | 15 | A07 and C2, 8 mm grid, 1 s each |
| Resolution | 20 | Both controls with smaller timestep, then 6 mm grid |
| Search | 45 | Three cluster winners and three seeded random controls, 6 mm |
| Validation | 15 | A07 and leading stable near-load challenger, 5 mm |
| Reserve | 5 | No planned simulations |

Each stage is separately capped and must be selected explicitly. Unused allocation stays unused. The 20% rate buffer, setup allowance, periodic advance reservation, and 150 s early stop reduce overrun risk. Automatic release is best effort. A lost runtime may consume more than the last estimate. Correct undercount with **PRIOR_CU** on reconnection. For long jobs, retain about 5 GB free in Drive for calibration, 10 GB for 6 mm cases and 16 GB for validation. Allow more if Drive trash or versions consume quota.

### Calibration limits
The GPU solver uses D3Q19 regularised lattice Boltzmann with Smagorinsky subgrid stress and voxel walls. It differs from OpenFOAM's finite-volume SST method. These are unpowered fixed-elevator screening cases. The controls use 14 m/s, the original incidence for each shape, a symmetric half-domain and full-aircraft force scaling.

The resolution stage can diagnose bias even if the first results disagree. Search requires all six control results to pass the last-window checks, stay within 20% lift, 25% drag and 0.06 absolute pitch coefficient of the OpenFOAM references, and change lift and drag by at most 10% across the resolution tests relative to calibration. These are coarse rejection limits. They cannot resolve the sub-percent gains seen in the previous study. Rechecking the leading candidate does not certify a design.

### Embedded files
The next cells reconstruct a private temporary directory from the bundled data and source. The source is also provided as a separate readable archive. Leave the cells unchanged for a compatible restart.
""")
code('''
#@title 2 · Initialise bundled inputs
from pathlib import Path
import base64, hashlib, io, os, sys, tempfile, zipfile, json
_osprey_parts = []
_osprey_code = {}
''',True)
payload=io.BytesIO()
with zipfile.ZipFile(payload,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for f in assets:
  info=zipfile.ZipInfo(f);info.compress_type=zipfile.ZIP_DEFLATED
  z.writestr(info,P(f).read_bytes())
data=base64.b64encode(payload.getvalue()).decode()
for i in range(0,len(data),84000):
 block='\n'.join(textwrap.wrap(data[i:i+84000],width=116))
 code(f'#@title Bundled data · part {1+i//84000}\n_osprey_parts.append("""\n{block}\n""")',True)
for f in sources:
 source=P(f).read_text()
 literal='\n'.join(repr(line) for line in source.splitlines(True))
 code(f'#@title Source · {f}\n_osprey_code[{f!r}] = (\n{literal}\n)',True)
digest=hashlib.sha256(payload.getvalue()).hexdigest()
code('''
#@title 3 · Check file integrity and isolate this session
_osprey_payload = base64.b64decode(''.join(_osprey_parts))
assert hashlib.sha256(_osprey_payload).hexdigest() == 'DIGEST', 'Bundled input changed'
# Keep the original experiment ID only for unchanged inputs, solver and checkpoint layout.
_model_code = {k:v for k,v in _osprey_code.items() if k != 'launch.py'}
_model_hash = hashlib.sha256(_osprey_payload + json.dumps(_model_code,sort_keys=True).encode()).hexdigest()
_osprey_id = 'bd98bc8f9f1fa70505a85431cc19e7c07462dc3b76019ca9e1d73a2da60d9ece' if _model_hash == '3071313889b92553f66b6690cc95bb8a38fbbea95583e9bff25c31cc27442363' else _model_hash
_osprey_work = Path(tempfile.mkdtemp(prefix='osprey-'))
with zipfile.ZipFile(io.BytesIO(_osprey_payload)) as z:
    assert set(z.namelist())==set(ASSETS)
    for f in z.namelist(): (_osprey_work/f).write_bytes(z.read(f))
for f,s in _osprey_code.items(): (_osprey_work/f).write_text(s)
print('Experiment',_osprey_id[:12], '· inputs verified')
'''.replace('DIGEST',digest).replace('ASSETS',repr(assets)),True)
md("""
### Run and monitor
The preflight is safe to repeat. Paid stages use the CUDA device assigned by Colab. No model name is required. The runtime needs CuPy, Google Drive access, compute capability 6.0 or higher for double-precision atomic addition, and sufficient free GPU memory. The GPU compiles and tests the kernel before simulation. If CuPy is missing, the GPU stage stops without falling back to CPU. A full case lasts one simulated second. ETA is based on throughput to date and excludes future checkpoint I/O.

The solver writes a durable result after each case. Long cases save floating-point populations and force history every five minutes and attempt a final snapshot on a budget pause. Short cases may restart from step zero after an abrupt loss. Keep **budget.json**, **experiment.json**, case folders and the snapshots together. Review **summary.csv**, **gates.json** and **review.html** after a run. For a failed job check **last_error.json**.
""")
code('''
#@title 4 · Run the requested stage
import importlib
def _osprey_execute():
    modules = [Path(f).stem for f in _osprey_code if f.endswith('.py')]
    previous = {m:sys.modules.pop(m) for m in modules if m in sys.modules}
    old = os.getcwd()
    os.chdir(_osprey_work)
    sys.path.insert(0,str(_osprey_work))
    try:
        importlib.invalidate_caches()
        import launch
        if STAGE=='preflight':
            launch.preflight()
        elif STAGE=='audit':
            from google.colab import drive
            from pilot import audit
            drive.mount('/content/drive',force_remount=False)
            audit(Path('/content/drive/MyDrive/Osprey/Colab-100CU-v1'),_osprey_id)
        else:
            launch.colab_run(STAGE,float(CU_PER_HOUR),float(PRIOR_CU),float(SETUP_MINUTES),OSPREY_START,_osprey_id)
    finally:
        os.chdir(old)
        sys.path.remove(str(_osprey_work))
        for m in modules: sys.modules.pop(m,None)
        sys.modules.update(previous)
_osprey_execute()
''')
doc=nb.v4.new_notebook(cells=cells,metadata={'kernelspec':{'display_name':'Python 3','name':'python3','language':'python'},'colab':{'name':'Osprey-100CU.ipynb','provenance':[]}})
nb.validate(doc);nb.write(doc,'Osprey-100CU.ipynb')
print(len(cells),'cells',P('Osprey-100CU.ipynb').stat().st_size,'bytes')
