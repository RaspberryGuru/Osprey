# Osprey · Pillow Talk PT01

M5.24.2 measures how much it costs to move work between Blood and WebGPU. It uses the full G025 pressure graph with 450,532 cells. The release includes the reference data, source, and a prebuilt Blood WebAssembly module. No Docker, Colab, npm or Python packages are needed.

## Run on Apple Silicon

1. In Terminal, change to the repository’s `M5242` folder and run `sh run.sh`. Keep Terminal open. Use macOS 15 or later with Xcode Command Line Tools, Python 3 and current Chrome. If your system offers to install the command line tools, complete that first.
2. The script uses Blood 0.0.28 from PATH if present. Otherwise on Apple Silicon it downloads the official 144 MB arm64 archive to temporary storage and verifies the pinned SHA-256 before extraction. It builds a native FP32 shared library, runs the single-thread baseline, then starts a read-only server on a random loopback port. No system install. The server only serves the benchmark assets, hardware metadata and numerical controls to local requests.
3. Chrome should open. If needed, paste the printed http://127.0.0.1 URL into Chrome. Use AC power, disable Low Power Mode for the comparison, pause competing workloads, keep the tab visible and click **Full benchmark**. **Quick check** is a shorter alternative. The native control is collected once per Terminal launch. A new browser run reuses it.
4. Check that the adapter looks like Apple hardware. A software label disqualifies hardware timing. Some browsers hide adapter details. Check chrome://gpu if the adapter is unidentified. Choose **Save JSON** even on HOLD. The file contains the hardware and browser labels, sample times, logical byte counts and numerical checks. It excludes the CFD fields and personal files. No results are sent anywhere automatically.
5. Press Ctrl+C in Terminal when done. For browser-only use, `sh run.sh web` skips the compiler, download and native timings. It still runs Blood WebAssembly and WebGPU. Avoid comparing the browser CPU speed to a native deployment.

## What to look at first

- **GPU vs native CPU** divides native single-thread Blood time by the time for eight batched pressure iterations including one complete solution readback. Above 1 favors the GPU. The GPU starts with the matrix, right-hand side and preconditioner resident. The CPU starts with arrays in process memory. Both initialize the iterative state from scratch inside the timed operation.
- **Batch vs step waits** divides eight separate submissions with a CPU wait at each boundary by a single submission for the same work. Both return one full vector. Intermediate dot products stay on the GPU. A ratio close to 1 means this particular batch buys little.
- **Two-case throughput gain** is twice the single-case time divided by elapsed time for two independent states. Full adds four states in the JSON. They share immutable input buffers on one queue. The test measures in-flight throughput, with no assumption that hardware executes kernels concurrently. It does not model four different geometries or four simultaneous CPU workers.
- **Logical triad rate** counts two FP32 reads and one write per element, four passes over 4,194,304 entries. Real DRAM traffic, web staging copies and cache hits are unobserved. Native triad rates are in the JSON too.
- Compare the signed dot and pressure update rows directly. The smallest payload can lose when gather, packing, dispatch, mapping or CPU completion costs dominate. If sparse edits are unknown, add the cost of discovering them before choosing that path. Pressure generally changes throughout a solve.
- Run twice with fresh launches before changing an operator assignment. Prefer the faster end-to-end path only when the gain exceeds normal run-to-run variation and the tail latency remains acceptable. A full solver decision still needs equal-residual and force-history comparisons against the optimized CPU solver.

## Timing boundaries

The timer spans packet creation and checking, packing for patches, queue writes, command recording, submission, synchronization, result mapping, copying or CPU reduction and acknowledgment. Compilation, allocation, plan creation, initial residency, output validation and rendering are excluded. Resident + fence excludes field readback. I/O writes include an empty submission and queue fence. Read and round-trip tests include a staging copy, mapping and a host copy. Logical transfer sizes exclude the in-process PT01 header. Rate is decimal GB/s.

Cases rotate within each group. Quick uses one warmup and seven timed samples for most paths. Full uses three warmups and 31 samples. CPU Wasm uses 5 or 13, gradient 5 or 15, single pressure blocks 3 or 11 and in-flight pressure blocks 3 or 7. Native uses two warmups and 11 samples with ctypes overhead. The p95 is nearest-rank and often the sample maximum in small groups. The saved samples are more useful than p95 alone. Browser timers include host scheduling and queue latency. A reported timestamp-query feature only indicates availability.

## Data and gates

The matrix, diagonal inverse and pressure RHS come from the first M5.23 Blood SIMPLE step. The nonuniform field is the OpenFOAM G025 iteration 320 pressure rounded to FP32 with Blood ghost values. These inputs exercise kernels independently. The signed control multiplies p by a copy with alternating sign. Indexed tests alternate between the original pressure and an artificial +1.25 change on evenly spaced entries. Both the sparse patches and the extra in-flight cases are synthetic workloads on real aircraft data.

The dot error is absolute difference from a JavaScript double sum divided by the sum of absolute products. Matrix errors are relative L2 against a double CPU gather. The gradient reference comes from the separate M5.23 face traversal. These must agree to 1e-5. The uniform gradient must vanish, the triad must agree within 1e-6 and the final patch mirror must preserve every bit. Timing-only rows use a check mark. The full matrix action is validated separately, including a readback from the resident timing path.

The small 288-cell duct runs 40 Jacobi-preconditioned conjugate-gradient steps with a true relative residual limit of 1e-4 and a relative solution error limit of 1e-3 against a direct solve. G025 runs eight fixed steps from zero. Solutions must match Blood Wasm within 1e-3 relative L2 and the final GPU residual is checked against the Wasm residual. This is a short performance probe. Its residual can still be large. PASS concerns these kernels and the protocol only. No production multigrid, complete SIMPLE loop, aerodynamic convergence, aircraft ranking or new flow cache is implied.

## Developer notes

- See PROTOCOL.md for the wire layout, state model and test cases. `bridge/math.blood` supplies both native and Wasm CPU kernels. `bridge/dispatch.blood` calls the WebGPU adapter import. WGSL handles GPU arithmetic. JavaScript owns the resource table, queue and timers. Python serves data and times native calls.
- Rebuild the included WebAssembly module with `sh build.sh` where Blood 0.0.28 and the wasm linker are available. Native builds use the exact same numerical source without the browser dispatch import.
- G025.bin is a 115,332,784-byte little-endian file indexed by G025.json. The Git checkout stores this input in compressed parts under `data/`. The launcher reads the parts in order into memory, or uses `G025.bin` when present. The launcher and browser both verify the complete checksum. A developer with the prior Linux M523/M5241 sources and their dependencies can regenerate it with `PYTHONPATH=../M523:../M5241 python3 extract.py JOB CPU_SO OUTPUT_DIR` using the archived G025 job and M5.24.1 reference library. The small duct comes from M5.24.1.
- Linux QA only uses `python3 qa.py LOCAL_URL OUTPUT.json --full` with Playwright and /usr/bin/chromium on a software adapter. Those flags are for that isolated test. Use Chrome's normal configuration on the Mac.
