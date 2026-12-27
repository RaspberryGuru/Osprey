# Osprey M5.2 — open-air FP64 qualification

Upload Osprey-Open-Air-FP64-v2.ipynb to Colab. The unversioned copy contains the same update.

If v1 disconnected during Step 3, first select diagnose on CPU and run all using the same Drive account. It reads the last recorded error, budget and report without starting CFD or changing project files. An early failure may have no saved error. The most recent saved error can predate a successful run. The solver, manifest compatibility, case data and restart format are unchanged.

For GPU validation, choose test, enter the current Colab rate, and run all on a dedicated compatible NVIDIA GPU. After normal completion the notebook requests runtime deletion unless AUTO_DISCONNECT is cleared. The estimated CU cutoff during simulation still requests release. Setup errors, exceptions and manual interrupts leave the runtime open for inspection. Copy the error, then select Runtime → Disconnect and delete runtime to avoid idle charges. Verify release and reconcile actual spending in Colab before continuing. Select preflight or review on CPU for the mesh audit or the completed force plots. The notebook contains the geometry, controls, solver, test anchors and plotting code. No repository credentials or package download is needed on a standard Colab GPU runtime with CuPy and SciPy.

## Scope and decision

The goal is to qualify the method for a future unattended comparison of sufficiently distinct designs. The test never starts an optimizer. It runs air2, air3 and fine, then only adds the existing C2 perturbation if all three pass. Domain mode runs the first two. Fine mode runs only fine. Test can reuse either subset.

| Case | Nominal domain | Fine spacing | Active cell centres incl. solids | Steps at the wall |
|---|---|---|---:|---:|
| air2 | 2× | 6 mm | 13,011,960 | 44,000 |
| air3 | 3× | 6 mm | 24,265,280 | 44,000 |
| fine | 2× | 3 mm | 21,613,952 | 88,000 |
| control | 2× | 3 mm | 21,613,952 | 88,000 |

All cases run one simulated second at 14 m/s. Incidence is 8° for A07 and 7.98144° for C2. Each is unpowered, rigid and symmetric. Both force windows use every finest-level step. The summary covers (0.6, 1] s split at 0.8 s. Moment is about (0.079, 0, −0.052) m, with the full symmetric force area 0.405 m² and chord 0.226815 m. The airframe comes from the original triangulated A07 geometry. Its stored coordinates were single precision. Working coordinates, wall fractions, population fields, grid transfers and load accumulation are double precision.

## Method

Each open boundary approximates freestream with incoming equilibrium populations and an eight-cell sponge on the outermost grid. The symmetry plane has specular reflection and no sponge. The nominal 2× domain has x from −2.400 to 4.032 m, y from −3.120 to 3.120 m and z from −1.632 to 1.632 m. The 3× domain scales each of those lengths by 1.5. Only y ≥ 0 is stored. Dimensions are rounded for alignment to the 24 mm outer grid. The 2× and 3× labels reference the approximate M5.0 dimensions. No finite box is identical to an infinite atmosphere.

The 12 mm and 6 mm regions nest inside the 24 mm outer domain. Fine and control activate a union of additional 3 mm boxes around both mirrored wing roots, tips, fuselage, booms, motor housings and empennage. See BOXES in grid.py for coordinates. It is static local refinement. Arrays use rectangular backing storage with active index lists. Deeper parent interiors are skipped. The geometry check casts rays along the nine unique link directions, tests wall clearance, and requires a cut distance for every fluid-to-solid lattice link. Linear Bouzidi–Firdaouss–Lallemand interpolation replaces simple midpoint reflection. A blocked second fluid point falls back to midpoint reflection. Sub-cell surfaces entirely between fluid nodes can be missed.

The solver uses regularized Smagorinsky D3Q19 on each grid. Acoustic 2:1 subcycling advances the child twice per parent update. Ghost cells use trilinear interpolation and midpoint time interpolation. Eight-child averages refresh two covered parent layers. Transfer preserves local interpolated density and momentum, with post-collision non-equilibrium scaled using molecular relaxation times. It does not apply an exact conservative flux correction or match the local eddy viscosity across interfaces. Domain and refinement studies are essential. The fine case changes spacing, local time stepping and interface placement together. This is a new experimental coupling, not a validated production flow solver.

## Gates and limitations

All thresholds below are diagnostic. Failure or an incomplete case yields HOLD.

- Between windows, require less than 5% drift in both forces and less than 0.02 drift in pitch coefficient.
- Against each case's OpenFOAM pilot, require less than 25% drag discrepancy, 20% lift discrepancy and 0.06 absolute coefficient discrepancy. These references have numerical uncertainty.
- Odd versus even mean differences must stay under twice the window limits. Adjacent-pair RMS gaps must be below 20% of each mean force and 0.05 in pitch coefficient.
- Relative to air2, require drag changes below 2% of the comparison case for both air3 and fine. Allow lift shifts below 3% for air3 and 10% for fine. Require absolute pitch changes below 0.01 and 0.02 respectively.
- The last control uses the previous C2 wing perturbation. The empirical drag guard takes the largest observed range of eight successive 50 ms block means and the two A07 drag sensitivity magnitudes. Require this guard below 2% of fine drag. Compare C2 minus A07 against the prior OpenFOAM response within the larger of 0.10 N and that guard for drag and 0.75 N for lift. This is a gross consistency check, not evidence that the earlier 0.009 N drag difference can be resolved.
- CONDITIONAL means coarse screening above the observed guard can be considered. It gives no trim, endurance, stability or design-convergence credit. The existing project rule requires two consecutive eligible drag improvements under 2% with equal lift, trim and controlled numerical sensitivity. The later search should distinguish design convergence from loss of runtime, timeout or exhausted budget. The latter events must preserve the last valid state without counting an iteration as converged.

## Recovery and spending

Use one session and the same Drive account as the M5.0 tests. The existing budget.json is updated under My Drive/Osprey/Colab-100CU-v1. Old flow outputs are unchanged. New files go in Open-air-FP64-v1. The session estimate uses the entered rate, 20% allowance, setup time and a shutdown allowance. The initial 6.25 CU floor was rounded up from a conditional re-estimate of the earlier ledger. The actual balance and rate in Colab take precedence. Set the session ceiling separately. The resolution stage still has a 20 CU cumulative ceiling. The experiment keeps 5 CU in reserve within 100 CU. There is no provider-side hard spending limit.

Store at least 12 GB free in Drive. Completed histories are checked and bundled after each case. For longer runs, two rotating snapshots save all levels, restricted interface values and the entire force history at coarse-step boundaries, typically every eight minutes when time permits. The program attempts a final checkpoint before the budget cutoff if possible. On reconnect it checks identity and SHA-256 and retries the previous slot on data corruption. A sudden disconnect can lose work since the last save. Closing a browser is not a reliable way to stop a Colab runtime. Use Disconnect and delete runtime if needed. Download Osprey-open-air-results.zip and retain the ledger and case folders.

## Local checks

Use Python 3.12 with NumPy, SciPy, Matplotlib, Jupyter, nbformat, nbclient and g++. From the source directory, run these commands individually. nvtest.py needs CUDA 12 NVRTC libraries on the loader path. The CPU startup replay needs approximately 16 GB of available memory.

    python make.py
    python check_nb.py
    python qa.py
    python test_transfer.py
    python check_bundle.py
    python start_test.py
    python pulse.py
    python nvtest.py

CPU startup data are numerical anchors only. The CPU ran four 6 mm steps and eight 3 mm steps for A07. These short startup samples are unsuitable for load estimates. The G4 run must test sustained stability, coupling, force drift and device compatibility. The local paid workflow test used synthetic forces. No live GPU, Colab billing or remote Drive was exercised.
