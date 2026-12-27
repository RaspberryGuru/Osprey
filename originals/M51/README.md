# A07 grid diagnostic

Two questions guide the decision to pause the full-airframe search. Does the grid reduce alternating forces? Can the wall model recover reasonable lift and drag for a simple airfoil?

## Uploaded data

The archive passed ZIP integrity checks. The two 8 mm CSV files match the prior upload byte for byte. All 159,095 sample times and the reported means, split windows, drift, odd and even means and stride-16 statistics matched recomputation to within 1e-10 in the recorded units. Comparisons use the 8 mm half-timestep case and 6 mm case at 63,638 steps/s. Each averaged force uses (0.6, 1.0] s. For the adjacent-step diagnostic, group consecutive odd and even steps into pairs and keep only complete pairs in this interval. Their RMS difference includes variation that cancels in the difference of group means.

Metrics.csv includes three cases. The last column is the share of mean-subtracted signal variance above 90% of Nyquist, using a one-sided, unwindowed discrete Fourier transform. For the matched pair this band runs from 28,637.1 to 31,819 Hz in simulation time. This is a numerical diagnostic. It is inappropriate to use those peaks as structural frequencies. The 6 mm grid has lower absolute fluctuation amplitudes even though much of the remaining variance is still near Nyquist. Sampling.csv gives alternative decimation offsets without an appended sample. Windows.csv uses complete pairs inside successive 50 ms windows. The chart uses 5 ms means and 10 ms bins for the gap, assigning pairs by midpoint.

The OpenFOAM reference comes from a different numerical method, without experimental validation. Changing voxel spacing also changes the discrete surface, lattice speed, relaxation and domain rounding. A two-grid comparison cannot establish convergence. The pitch change of −0.0351 exceeds 0.02 and the drag change of −12.65% exceeds 10%. The 6 mm lift is 12.07 N, far below 38.18 N in the OpenFOAM pilot. Time-window drift alone does not qualify a model for ranking.

## CPU section experiment

The separate diagnostic reuses the regularized D3Q19 cell update with no variation along the span. It changes the spanwise boundary to a homogeneous plane, removes lateral damping, and uses a 6 × 4 chord domain with an outer sponge. It tests a nominal NACA 2412 with closed trailing edge, Re 210,000, 8° incidence, 38 cells per chord and lattice speed 0.03666572. This roughly matches the 6 mm run's reference-chord resolution. The section and full-aircraft force coefficients are not interchangeable.

Each test uses eight chord transit times, split into four for startup and four for reporting. A second sample places the same section half a cell higher. The control reflects at the midpoint of each cut link. The alternative uses linear Bouzidi–Firdaouss–Lallemand interpolation based on the actual intersection along links between a fluid and solid cell. Force uses incoming plus outgoing populations with uniform rest pressure removed. The method cannot detect a thin feature that passes entirely between fluid nodes. The reference polar is the project's XFOIL 6.99 NACA 2412 at Re 210,000, Ncrit 5. It has its own transition model and is an independent comparison only. The lattice model does not resolve the viscous sublayer. A separate symmetric zero-angle NACA 0012 smoke check used 20 cells per chord for one chord transit and produced a final-half mean CL below 1e-6 in magnitude.

At both offsets, interpolation reduced the adjacent-pair drag-coefficient RMS by more than 97% and the mean drag coefficient by 25–27% over the reporting interval. The mean lift coefficient only rose to 0.255 and 0.342, versus 1.0392 for XFOIL. Mean drag remained 0.143–0.160, versus 0.01822. Lift shifted substantially between the two reporting halves in all four cases. None meets a 5% lift-drift check. These short runs demonstrate a numerical sensitivity, not converged airfoil coefficients. The results motivate a section resolution and domain study before any further aircraft optimisation. A full 3D implementation of the alternative has not been tested.

## Budget

The ledger recorded 4.4298 CU including adjustments. The last session used 1 CU/h in the estimator. Substituting the earlier same-GPU rate of 12.35 CU/h for only that session gives 4.4298 + 0.15988 × (12.35 − 1) ≈ 6.24 CU with the same buffer, setup and shutdown allowances. This is conditional. The earlier A100 session also used an entered rate of 12.35 CU/h. Check the Colab account for actual usage. No additional paid compute was used in this review.

## Reproduction

Use Python with NumPy, SciPy and Matplotlib and a C++14 compiler. Run from the extracted directory with the user's original ZIP. The scripts do not need Drive access. The section results CSV is generated from full-step data and excludes the final fractional overshoot beyond eight transit times.

    python chart.py /path/to/Osprey-A07-results.zip
    python section.py make
    python section.py 38 0 0
    python section.py 38 .5 0
    python section.py 38 0 1
    python section.py 38 .5 1
    python section.py 20 0 1 0 0 1
    python summary.py
