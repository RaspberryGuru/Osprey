# M5.33 · final hardware check and generation screening

The goal is fewer solver iterations per useful airframe. No campaign settings change. This is the last device comparison. The generation planner also works offline with the archived data.

## Run

From the repository root on Apple Silicon with macOS 15+ and Xcode Command Line Tools, run `sh M533/pair.sh`. The default runs locally. For an existing rental use the supplied standalone script with `--both`, or set the host, port, username and pinned host-key fingerprint as in M532. Only use a rental you still control. A password goes directly to SSH. The paired launcher transfers a source archive and returns the result files. It leaves the remote work directory for recovery. No rental is required.

Leave the desktop quiet through both 320-step solves. There is an optional normal-use window afterwards. Browsing or other app activity is neither detected nor recorded. Paired runs write local progress to local.log. Results go in Osprey-M533-results.zip. Use `--quick` for a wiring check only. To run without any GPU work use `python3 M533/builder.py` to reproduce the screening analysis.

## Solver

- Reuse one allocation and one G025 case with two pressure hierarchies. Native builds the hierarchy from first-step values as in M5.31. Frozen uses the checked M5.32 parent maps. Every step recomputes coefficients and solves the equations. Parent maps belong only to G025.
- Both plans check steps 1–4 and 241–244 against the archived OpenFOAM screening criteria. Timestamp a separate step 241 by kernel and grid size where available. Splitting passes affects timings. Restore the fields before each block, check decisions and forces against the corresponding graph, and alternate ABBA before and BAAB after the sustained trajectories.
- Each full trajectory checks continuous steps 1–320, including Blood reductions and final 80-step OpenFOAM means. The full solves always run in native then frozen order. Interpret them alongside the counterbalanced windows. Different graphs can require different numbers of pressure cycles. This is a controlled graph comparison using a common driver.
- Observe thermal limits and GPU activity when exposed by macOS. Read process priority without changing it. WebGPU queue priority is unavailable. Optional `sh M533/run.sh --full --power` uses the M531 noninteractive powermetrics sampler with existing authorization only. It is off by default.
- A separate stress window compares regular execution to bounded yields after unusually slow steps while a CPU thread copies arrays. Time includes yields. No pacing change is applied to the solver. Synthetic copies do not reproduce browsing.
- Full hardware results are required for timing estimates. Linux smoke mode uses `sh M533/run.sh --software --smoke` and checks basic operation only. Run `python3 M533/test533.py` for the planner and report tests.

## Generation planner

The archived M532 ranks contain 228 valid M5.17 designs. Select a schedule on the first seven available generations by minimizing total steps while keeping every winner, at least 90% of top-four places and at least three in each generation. Break ties by total top-four retention. Use only the three-condition trim rank available at each cutoff. Rerank only survivors. Keep boundary ties and unscored entries for review. The later three generations are excluded from schedule selection. All ten had already been analyzed in M532, so this retrospective split still needs independent confirmation.

The selected plan keeps half after step 120, then six after 160. On the three later generations it keeps all winners but only 10/12 top-four places, below the 11/12 minimum. Leave automatic pruning disabled. Future campaign integration should track discarded challengers and preserve diversity.

The projection assumes three distinct elevator settings on every candidate and three additional full conditions on finalists. Sum measured G025 step prefixes, counting completed iterations once. No concurrent speedup assumed. The clock excludes meshing, candidate creation, checkpoint IO, output and any costs of switching cases. This estimates serial solver work only. It does not validate other airframes, estimate their trim quality or measure an end-to-end generation.
