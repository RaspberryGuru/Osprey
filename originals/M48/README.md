# Osprey / First evolutionary wing search

**Keep A07.** This pilot exercised the full selection loop without spending Colab units. No outer-wing variant demonstrated a reliable drag reduction. The strongest reason to continue is that many geometry changes can be screened cheaply, and the wing-only model can be checked against whole-aircraft simulations before promoting a design.

![First generation](Search.png)

## What ran

The 1.8 m A07 airframe was held fixed inboard of 503 mm on either side. Chord and twist change smoothly from there, with parameters at 670 and 900 mm. The reference chord is defined before sculpting the tip. K-means assigned 8,192 Sobol samples to three clusters based on the shapes of their chord and washout curves. The cheapest wing drag estimate among eligible members advanced from each cluster. A07 was retained as the control.

| Cluster | Sampled | Eligible | Selected row | Chord change at 670 / 900 mm | Washout change at 670 / 900 mm | Smallest nominal material outside secondary bore |
|---|---:|---:|---:|---:|---:|---:|
| A07 | — | — | — | 0 / 0 | 0 / 0 | 1.10 mm |
| C1 | 2,389 | 460 | 5281 | −1.30 / −0.13% | −0.97 / +1.93° | 0.545 mm |
| C2 | 3,390 | 2,751 | 6343 | +8.58 / −2.07% | −0.17 / +1.64° | 0.505 mm |
| C3 | 2,413 | 1,912 | 5109 | −6.27 / −1.73% | −0.78 / +1.10° | 0.593 mm |

Two original selections cut into the straight secondary spar bore. Those runs were interrupted and replaced. The corrected population screen takes about 1.6 seconds locally, including the added 0.5 mm nominal cover gate, lifting-line calculation and clustering. The minimum is a geometric screen only. The proposed challengers all reduce material around the secondary spar. Retaining A07 preserves more of that margin.

## Reading the CFD

![Force history](Results.png)

Each complete one-second run uses an independently initialised solution, with mirrored full-aircraft forces. The 0.6–1.0 s window supplies averages. Corrections use the previous A07 drag-versus-lift slope. The finer check changes mesh, solver and incidence together. Reported differences compare each candidate with its control within the same test. Negative deltas favour the challenger.

| Shape | Test angle | Mean lift (N) | Mean drag (N) | Wing estimate ΔD (mN) | Adjusted 1 s ΔD (mN) | Adjusted finer steady ΔD (mN) |
|---|---:|---:|---:|---:|---:|---:|
| A07 | 8.000° | 38.176 | 9.6552 | 0 | 0 | 0 |
| C1 | 7.985° | 38.166 | 9.6571 | −10.2 | +4.0 | −4.5 |
| C2 | 7.981° | 38.143 | 9.6644 | −9.7 | +16.2 | +12.4 |
| C3 | 8.044° | 38.146 | 9.6537 | −8.6 | +4.7 | −3.5 |

The wing estimate was optimistic for every finalist in the transient comparison. C3 had marginally lower raw drag but also carried less lift. C1 and C3 switch sides of zero on the finer steady check. C2 loses in both. At 14 m/s the largest adjusted transient penalty corresponds to about 0.23 W of aerodynamic power. Even that small effect should be treated cautiously.

All four transient and four independent steady checks pass the force-window criteria. The initial SIMPLE fields did not meet the moment drift threshold, so the initial phase is excluded from the ranking. Peak local Courant numbers reached approximately 35. A second timestep study, greater spatial resolution, actual trim and updated masses would be needed for a quantitative claim. Pitching moment changes sign between methods. The one-second runs each took 752–782 seconds of wall time with concurrent jobs on four shared CPU cores, excluding initialisation. No high-frequency behaviour or endurance gain is established.

## Evolution and the 100 CU decision

A07 remains the incumbent. C1 and C3 had the smallest worst drag penalties among the challengers. They and A07 generated 4,096 proposals by crossover and mutation. Of these, 2,518 passed the screening gates. Rows 2713, 685 and 3334 are the new cluster leaders, each at the −3% tip reference chord bound. This is a signal to examine the bound and the proxy. All three are untested in CFD. The pilot intentionally ends after one CFD generation.

**Build a small calibration notebook before committing the full 100 CU.** The cheap part already runs in seconds on a CPU. Time a GPU solver on A07 and C2, including geometry preparation, settling and data transfer, and repeat with smaller time steps. Compare its force curves against these controls before using it to select parents. The current OpenFOAM scripts use CPU executables. A Colab GPU allocation alone will not accelerate them. Keep a control and add a random eligible case to future rounds to test whether the proxy beats random selection. A wider family of changes with larger aerodynamic effects will be more informative than additional fine tuning of these four parameters.

## Files

The offline viewer displays the solver wall, pressure coefficient, change from A07, and geometric movement relative to A07. The last mode shows the prescribed redesign, not elastic deformation. The material margin, solver details, approximations and reproduction steps are in METHODS.md. generation1.csv and generation2.csv use zero-based indices. B denotes A07, T the transient case, F the finer steady check. See transient.csv, fine.csv, balance.csv and parents.json for the numerical decision trail.
