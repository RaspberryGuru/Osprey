# A07 cruise refinement in Colab

Open **Osprey-A07.ipynb** in a CPU runtime. The notebook downloads the required inputs from a pinned GitHub commit and checks the SHA-256 digest of each combined archive. Allow Google Drive access for restart support. The default study is **next_grid**. Choose **cruise** to reproduce just the small case.

## Startup fix for the v1912 IOstream error

If an earlier copy stopped with `error in IOstream "sha1"` immediately after `Starting time loop`, open the current notebook and run all four steps. Keep the same Google Drive account and study. A failure before iteration 1 writes no field checkpoint. Previously completed checkpoints remain compatible. Paused and failed jobs now export a separate `-incomplete.zip`.

The version banner and checkMesh alone cannot confirm that forceCoeffs works. The startup error reproduced on Debian 1912.200626-3+b1 with the N6 case. Step 2 now downloads Debian 1912.200626-1+b1 for Linux amd64 from the Debian package pool, verifies both SHA-256 digests and unpacks the solver and libraries in the runtime. Step 3 selects the exact executable and serial libraries for each child process, even with another installation on PATH. Force and moment recording stay enabled. No system package replacement or runtime deletion is required.

## Provenance

The input archives contain selected OpenFOAM v1912 files. The numeric suffix after .gz orders the parts, starting at 00. Concatenate in numeric order before opening outside the notebook. Each archive includes the initial fields, solver dictionaries and binary mesh needed for a serial run. No CAD installation or remeshing is required.

| ID | Cells | Geometry | Source |
|---|---:|---|---|
| native6 | 338,522 | A07, 8° | Original M5.5 |
| curve | 338,522 | Cambered, 2° | Original M5.5 |
| curve8 | 864,685 | Cambered, 2° | Original M5.5 |
| curve10 | 1,483,511 | Cambered, 2° | Original M5.5 |
| curve12 | 2,373,362 | Cambered, 2° | Newly deformed recovered N12 grid |

For curve12 the recovered native12 mesh and system dictionaries were combined with the original angle2 initial fields and force directions. The archived [deformation script](../originals/M55/pitch.py) was applied with 5.99, 0.025 and 3.42, following [finewing.sh](../originals/M55/finewing.sh). The four earlier reference means are in [steady.csv](../originals/M55/steady.csv). The optional transient mode uses the selected case's force directions and the archived transient solver settings.

## Checks before release

Local testing used double precision OpenFOAM v1912 on Linux. The uninterrupted N6 candidate replay matched every recorded force sample. Stopping and restarting at iteration 80 gave 8.23650 N drag, 37.47660 N lift and −0.000451 pitch coefficient over the final 20 iterations. The results ZIP was reopened after restoring the completed checkpoint. The other four meshes were checked and run for two steady iterations each. A short transient test exercised a restart at four steps. These startup checks do not provide converged loads.

The N12 mesh passed standard checkMesh. Extended checks reported three faces with poor tetrahedral decomposition, three small cell determinants and 109,223 concave cells. Treat the comparison as exploratory. Earlier grid pairs still disagree on drag and moment. A full N12 run and the one-second transient comparisons remain to be evaluated. The Google-hosted runtime and Drive integration were not tested locally.
