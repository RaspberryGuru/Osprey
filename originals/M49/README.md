# Osprey · Colab GPU calibration pilot

Open [Colab](https://colab.research.google.com/) and choose **File → Upload notebook**. Upload only **Osprey-100CU-Review.ipynb** (the local build is named **Osprey-100CU.ipynb**). The 2 MB file contains the data and source code. The companion archive is for inspection and reproduction. No private repository access is needed.

## After the L4 calibration

Use the same account as the original run. On a CPU runtime, set **STAGE** to **audit**, run all and approve the Drive mount. No GPU is needed. This review prints both control comparisons from the raw histories without changing the folder, budget or previous report. The **resolution** stage is an optional diagnostic. Do not run it to unlock search after a failed calibration. The existing gates require both original controls to pass.

The GPU kernel measures pitch around (0.079, 0, 0) m. Both OpenFOAM system/controlDict files specify (0.079, 0, −0.052) m. The review now adds 0.052 × (D cos α − L sin α) / (47.78676 × 0.226815) to every raw pitch coefficient before evaluating stability and discrepancy. Raw JSON files and checkpoints retain the old reference and experiment ID. New reports and search gates use the translated values. Any original report remains unchanged during audit. The correction has no effect on drag or lift.

L4-calibration.csv uses the rounded console means. The raw histories are needed for exact window checks. The original window flag indicates at least one drift failure for each case. This does not diagnose aircraft stability. The outer wing between 503 and 775 mm reaches just three occupied vertical cells at each span station on the 8 mm grid. This is one possible source of error. Avoid ranking shapes from this calibration.

## First session

1. The default **preflight** uses a CPU and requires no Drive access. The notebook has passed this check in a fresh local Jupyter kernel. You can repeat it on a Colab CPU before paying for a GPU.
2. Use a dedicated hosted Colab runtime without unrelated unsaved files. In cell 1 set **STAGE** to **calibration**. Select a G4, L4, H100 or another compatible NVIDIA GPU and set **CU_PER_HOUR** to the displayed rate rounded up. Leave **PRIOR_CU** at zero if there was no prior spend. Include any CU billed during an earlier failed launch in the cumulative prior spend. Increase **SETUP_MINUTES** if you already spent more than three minutes on this GPU.
3. Choose **Runtime → Run all** once. Approve the Google Drive mount. Leave the tab open. The GPU stage runs the CUDA self-test and two one-second flow simulations. It does not automatically launch any later stage.
4. Verify Colab released the runtime. Use **Runtime → Disconnect and delete runtime** if it did not. Stopping a cell alone may leave a paid instance assigned.
5. In **My Drive → Osprey → Colab-100CU-v1**, download **review.html** and open it locally. Review **summary.csv** and **budget.json** before spending more. The per-case **done.json** files include the force samples. If the job failed, check **last_error.json** and the cell output.

## Budget and recovery

The four allocations are 15 CU for calibration, 20 for resolution checks, 45 for a small search and 15 for validation. Five CU are kept in reserve. Stage spending is cumulative across launches. Timing is based on the rate entered, padded by 20%, with a setup allowance, ledger reservations, an early cutoff and a best-effort runtime release timer. This is not a provider-side spending cap. Idle time, a lost connection, runtime stalls, authorisation prompts, changing rates and delayed Drive synchronisation can lead to differences. Colab's displayed balance is authoritative. Enter cumulative earlier experiment use as **PRIOR_CU** if the ledger is low. Never reset the folder to work around an exhausted allocation.

Use one session at a time. The notebook detects the CUDA device, checks for compute capability 6.0 or higher and compiles the kernel on the selected runtime. Free GPU memory requirements are approximately 3.6 GB for calibration, 7.1 GB for resolution and search, and 11.2 GB for validation. The grid and time step stay fixed for each case.

You can switch GPU types between sessions. Enter the new CU/hour rate on every launch. The original H100 notebook and this release share the same experiment ID and budget folder. Resume by selecting the same stage and mounting the same Drive account. Completed cases are reused. A long case writes the full 19-population field every five minutes and attempts a final write when pausing on budget. Each snapshot has an integrity check. On failure the reader tries the preceding slot. An interrupted short case can restart from zero. Old snapshots are retired after a durable result. Allow approximately 5 GB free for calibration, 10 GB for resolution or search, and 16 GB for validation. Check actual Drive quota and trash before each later stage.

## What this test measures

The original CPU screen was already fast. The experiment tests the cost and accuracy of an independent GPU flow solver. It reuses the M4.7 A07 sealed aerodynamic surface, the M4.8 C2 deformation and unadjusted force references, the 4,096 proposed offspring and the earlier NACA 2412 polars. C2 is a deliberately different control. The selected GPU runs a CuPy CUDA D3Q19 regularised lattice Boltzmann solver with Smagorinsky subgrid stress, halfway bounce-back and a sponge at the outer boundaries. It does not reproduce the OpenFOAM equations or mesh. Model differences, unresolved thin sections, finite domain, staircase walls, unpowered flow and turbulence modelling can obscure sub-percent design changes.

A07 uses 8° and C2 uses 7.9814° at 14 m/s. The reference mean forces are 9.6552 N drag and 38.1759 N lift for A07, and 9.6644 N and 38.1426 N for C2. These are OpenFOAM values, not measured GPU output. Compare raw forces at the same incidence. Force signs use freestream and normal axes. The mission load correction uses the earlier approximate drag slope. No trim, propulsion or flight safety claim follows.

The first two cases use an 8 mm half-domain grid, about 16.1 million cells, and approximately 31,819 steps per simulated second. The optional resolution stage compares a smaller timestep at the same spacing and a 6 mm case. Automated gates are coarse discrepancy checks. A failed control blocks the candidate search. A pass alone cannot justify millinewton-level ranking. The search stage samples three cluster winners and three random eligible controls with a 1 mm spanwise bore clearance recheck. The final stage compares A07 and the leading stable near-load case at 5 mm. Each stage needs a manual start. Availability of sufficient CU for the full queue depends on actual GPU throughput.

## Local verification

The notebook was run through nbclient with a fresh CPU kernel. Numerical checks cover the shared CPU equations, uniform flow, zero flow, obstacle force sign and restart. The CUDA source compiled offline with NVRTC 12.9 for sm_89, sm_90 and sm_120. A separate 400-step, 20 mm CPU stability probe used the A07 shape. Its grid is deliberately too coarse for performance prediction. Pipeline checks cover all 24 supported geometry and spacing combinations, corrupt snapshots, interrupted and resumed runs, lost session accounting, wrong hardware, cost cutoffs and stage transitions using test doubles where appropriate. No live GPU, Colab billing, runtime-release API or cloud Drive I/O was exercised locally.

To inspect the source, extract the optional ZIP. Use Python 3.11 or 3.12 with NumPy, SciPy, g++, Jupyter, nbformat and nbclient. Run python tests.py and python test_launch.py from the extracted folder. The latter uses synthetic services and placeholder forces. Use python make.py to rebuild and python check_nb.py to execute the default CPU stage. The hosted GPU path needs the standard Colab modules and CuPy with NVRTC.
