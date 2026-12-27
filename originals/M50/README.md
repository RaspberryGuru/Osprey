# Osprey A07 time-step diagnostic

Upload only Osprey-A07-Colab.ipynb to Google Colab. Choose a compatible GPU on the same Drive account. Change MODE to paired, enter the current CU_PER_HOUR, check the budget fields, run all and authorize Drive. The default preflight runs on a CPU. To plot finished results, use review on a CPU. Paid modes request unassignment of the dedicated hosted runtime. Verify disconnection to avoid idle charges.

Keep the original Osprey/Colab-100CU-v1 folder. The notebook adds sessions to budget.json and keeps the original CFD outputs intact. It writes to A07-diagnostics-v2 beneath that folder. Download Osprey-A07-results.zip after paired finishes. If a session stops, repeat the mode on the same Drive with the current rate. Set PRIOR_CU to the cumulative previous project spend if higher than the estimate. The 1.13 CU starting floor reflects the earlier L4 calibration. No provider billing API is available. The new session ceiling of 5 CU is an estimate including setup and a 20% buffer. Colab charges may differ. Keep 5 GB free on Drive for paired and at least 10 GB for the optional larger checks.

## Measurement plan

The A07 half-domain masks use the original voxel coordinates from M49. The earlier FP32 kernel runs unchanged with a distinct three-component accumulator for each timestep. Sending 64 steps to the GPU between transfers reduces synchronization. The returned CSV includes every step, including the final short batch. The report also reproduces the legacy selection of every 16th step plus the final sample, computes both parity means, and calculates the pitch coefficient at (0.079, 0, −0.052) m. All statistics use the sampled instants in (0.6, 1] s and equal weights per timestep. The half-step case uses 63,638 steps for 1 s, with lattice speed and viscosity scaled to preserve physical speed and viscosity. Changing timestep affects lattice Mach number and relaxation time. Finer time spacing alone cannot remove wall error.

The optional precision check runs a double-precision field for the half-step case. The optional mesh check uses 6 mm instead of 8 mm, with the same half-step duration and FP32 fields. Both require the completed half-step control. Each is a separate paid launch. The mesh check also changes the rounding of the outer box. There is no automatic candidate search. The OpenFOAM comparison is an engineering screen and cannot establish aerodynamic accuracy on its own.

## Geometry screening

The separate screen.py tests whether the gridded geometry preserves an intended chord change across four vertical alignments. It evaluates A07 and seven comparison designs on each of two grids. The span interval is 503 to 775 mm. At each span station the occupied chord equals the number of solid x columns times the grid spacing. Differences are always relative to A07 at matching alignment. The reference is the nominal chord change after scale and washout, with the curved tip excluded. A review flag means the mean delta changes sign with grid phase or the RMS discrepancy equals or exceeds the RMS nominal signal. This is a conservative geometry diagnostic. It neither estimates drag nor rejects an airframe. For the 8 mm grid all three heuristic winners reverse sign. On the 6 mm grid two remain flagged. Treat small apparent improvements cautiously.

## Local verification

The notebook was executed in an isolated Jupyter CPU kernel. The separate test harness simulated CuPy transport and Colab services, checked the ZIP, the combined budget and interrupted-run recovery. NVRTC compiled FP32 and FP64 kernels for sm_89, sm_90 and sm_120. No live CUDA execution or paid Colab session was available.

CPU replay CSVs contain just the first 32 timesteps on cropped A07 domains, with columns D in N, L in N and corrected Cm. They test initialization, not flight performance. Baseline steps 16 and 32 agree with the earlier L4 run to 0.0002 absolute tolerance. CPU transport tests use the compiled cell routine with a small obstacle and compare 64 plus 11 steps with 75 single calls. Simulated service data are excluded from the output archive.

## Reproduction

Use Python 3.12 with NumPy, SciPy, Matplotlib, nbformat, nbclient, ipykernel and g++. Run these commands from M50. CUDA compilation additionally requires libnvrtc.so.12 on the library path.

    python make.py
    python check_nb.py
    python cpu_api.py
    python cpu_replay.py baseline half_dt double grid6
    MPLBACKEND=Agg python checks.py
    python check_bundle.py
    python nvtest.py float32
    python nvtest.py float64
    python screen.py

The included M49 inputs are for reproducing the geometry check and optionally rebuilding the packed masks with freeze.py. Rebuilding masks or changing numerical code may invalidate checkpoint identities. Use the delivered notebook unchanged to resume.
