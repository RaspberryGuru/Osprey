# Osprey M5.32 · matched Apple Silicon experiment

Run from a clean checkout of the same commit. The standard path needs macOS 15+, Apple Silicon, Metal, Xcode command-line tools and public HTTPS. No Docker or elevated permissions. M529 bootstraps the same Blood 0.0.28 and wgpu 0.31.1 dependencies as M531. Use idle machines with sleep disabled or power attached.

```sh
sh M532/run.sh --full --out mac.json
python3 M532/compare532.py m1.json m4.json comparison.html
```

The paired launcher takes OSPREY_HOST, OSPREY_PORT, OSPREY_USER and OSPREY_PIN (SSH SHA256 host fingerprint) from the environment. Run `sh M532/pair.sh` in a clean confirmed checkout. It archives committed HEAD, checks the remote host before login, then uploads only M527–M529, M531 and M532 via SSH. Enter the rental password directly at the SSH prompt. The local run starts once the remote archive passes its checksum. The rental prints progress to the terminal. Local progress goes to local.log in the announced output directory. Both use temporary build environments. The remote folder remains available for recovery. A dropped connection may require a rerun. Reports are checkpoints for inspection, not restarts. Share Osprey-M532-results.zip. No login details are included in the repository or result archive.

The default is full. Use --remote-only or --local-only for separate runs or --quick for wiring checks. Keep the same mode on each device. The standalone launcher supplied separately pins the revision and the current rental's SSH identity. Never put rental details in a public commit.

## What is measured

1. Replay a fixed G025 pressure graph. The compressed integer parent lists in parents.npz come from one cold M527 CPU step with Blood 0.0.28. To regenerate in a development tree run `python3 freeze.py /absolute/path/to/kernels.so` from M532 with M527/M528 symbols available. Regeneration may change matching ties, so distribute one copy to both systems. Hash the full hierarchy before use. Recompute matrix values, factors and fields every iteration.
2. Replay the same down and up sweeps and fine SpMV with controlled inputs. These use real connectivity and manufactured fields to keep workload identical. Timings include submit and completion. Also timestamp the live step 241 pressure system where supported. Live cycles can differ and split passes alter GPU timings.
3. Time grouped readbacks against serial execution at widths 2 and 4, with four alternating pairs and 16 steps per lane from cold and late states. A 2 GiB reserve can reduce width. When a candidate qualifies, repeat a pair over 32 steps per lane. The geometry is shared, solution fields are independent. Each step checks loads, pressure cycles, restarts and SGS decisions. Compare modes at the same width.
4. Reorder the fine sparse pressure multiplication inside the complete solver. Remap the vector, refresh coefficients and scatter the result on-device. Preserve summation order and physical numbering elsewhere. Time short alternating windows and two continuous 320-step trajectories. Check against Blood and archived OpenFOAM using the existing numerical screens. Compare every step against natural order. Count setup separately and include it in selection.
5. Run a six-step late solver window with zero, one or two competing CPU copy threads, rotating order. Ratios include host scheduling effects and memory contention.
6. Replay anonymous within-generation ranks from 228 valid M5.17 candidates in ten archived generations (001–004, 012, 018, 021, 025, 028, 031). Rebuild ranks.csv with `python3 rank532.py <generation ZIP paths>` using those archives. One invalid entry is excluded. Average the last 40 iterations at each cutoff through 240, then use 241–320 as the late mean. Compare cruise lift, drag and L/D to their own late ranks. Separately compare cruise L/D and a three-condition trim proxy to the actual eligible-first campaign order. The proxy uses only the 0 and ±3° elevator curves and weight, with local linear trim, a 6° cap and fixed support, moment and drag scales. This is retrospective VelaCFD data. No automatic pruning or new geometry solves. The three-condition proxy costs three trials per design.
7. Write a per-device recommendation. At least three of four paired wins and 5% median speedup are required. Batching must also gain 5% on the longer pair. Spatial ordering needs 5% including setup on the integrated run. Never combine independently timed changes. Hardware full mode only. Keep 128 threads and default to serial. Profiles are advisory and apply to this workload. No campaign settings change.

## Checks

`python3 M532/test532.py` tests selection, rejection and historical ranking. `sh M532/run.sh --smoke --software` is a short functional test for Linux with Blood, clang and software Vulkan available. Smoke tests use one step per lane and one step per layout plus the archived eight-step control. Quick uses six steps per lane and eight per layout. Neither qualifies performance. Use matched hardware full runs for the actual comparison.
