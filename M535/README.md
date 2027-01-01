# Osprey M5.35 · Overnight evolution

This is an exploratory 15 m/s powered cruise search. Each generation requests 32 distinct airframes. Each aircraft can require several CFD conditions. The G025 powered reference is a solver regression check only. The first generation starts from new combinations of parametric components.

## Run on Apple Silicon

Use macOS 15 or later, Xcode Command Line Tools, native Docker Desktop with Linux containers, and an internet connection for initial dependencies. Keep the laptop plugged in with its lid open. Allow about 25 GB of free local space to start, including the Docker image and temporary checkpoints. Use a local folder shared with Docker. Avoid synchronizing the live scratch directory.

From the repository root on branch `m5242-pillow-talk`, start Docker Desktop and run

```sh
sh M535/run.sh
```

Open **http://127.0.0.1:8535** after the campaign starts. The read-only viewer updates every seven seconds. It needs no external web assets. Select an aircraft and drag to rotate. Switch between surface pressure coefficient, speed-colored particles and plain geometry. Filter by camera, pod, tractor, wing, wingtip, bridge or H-tail. The snapshot label gives the actual operating point tag and iteration. Close the browser tab to save GPU resources while CFD continues.

Docker builds the ARM64 CPU mesh worker. Each worker has networking disabled and receives one slot directory. The solver runs directly on the Mac with Blood 0.0.28, FP32 WebGPU through Metal and four host threads. The launcher reuses the M5.29 bootstrap and M5.34 native lane. Keep M527, M528, M529, M534 and M535 together. The bootstrap checks the downloaded compiler and installs Python dependencies temporarily when needed. The container uses OpenFOAM v1912 mesh utilities, CGAL and Manifold. No Compose, Colab or separate Mac is needed.

### Options

- Default output is `~/Osprey-M535-night01`. Use `--out "$HOME/Osprey-M535-night02" --seed 536` for an independent experiment.
- `--mesh-workers 2` is the default. Switch to 1 if memory pressure rises. The GPU runs one case at a time. Mesh workers can work ahead of it.
- No time or credit cap. The default pauses after 12 generations without a strictly better eligible record, starting from the first eligible leader. If no candidate qualifies, the search continues. Use `--plateau 0` to disable the plateau guard, or `--generations 8` for a total generation limit including restored generations.
- `--smoke` uses a separate default folder, one aircraft and very short panels to check the installation. Its scores cannot qualify. `--port 0` disables the viewer. Linux developers with the same installed mesh utilities and verifier can use `--local-mesh` and a CPU Vulkan adapter with `--software --smoke`.
- To request a candidate, put a JSON object in `inject.json` in the campaign folder **before** the next plan is frozen. For example `{"podShape":"legacy","duct":"off","camX":-330,"cam":5,"fins":4,"finX":265}`. This overrides fields of the last immigrant. It still has to pass all checks. The saved plan includes the request. Inactive or invalid overrides stop planning so the request can be corrected.

### Stop and resume

```sh
touch ~/Osprey-M535-night01/PAUSE
# After the runner exits, remove only the marker and resume.
rm ~/Osprey-M535-night01/PAUSE
sh M535/run.sh
```

Use `STOP_AFTER_GEN` instead of `PAUSE` to finish a generation first. In-flight work may take minutes to finish. Ctrl-C also requests interruption. Keep the exact source revision, adapter, NumPy, WebGPU, seed, mesh mode and output path for resume. A single writer lock protects the folder. The device reference check runs again on launch. Meshes, case boundaries and stage results are saved during a generation. An interrupted condition can replay from its previous saved stage. A checksum protects saved fields. No flow state is reused between geometries. A low-space pause is checked before new mesh jobs at 3 GiB free.

Every completed generation has `gen-NNN/summary.json`, `ranking.txt`, candidate directories and a sibling `gen-NNN-review.zip` for sharing. Raw CFD meshes and restart arrays are released after archiving. Keep the full campaign folder for resume. Root files include `progress.json`, `reference.json`, `leaderboard.json` and `knowledge.json`. Case JSON contains force histories and elapsed seconds. Mesh timing includes retries in `mesh-audit.json` for normally completed workers. To reopen results after shutdown, run `python3 M535/dashboard.py ~/Osprey-M535-night01`. The standalone viewer also accepts the parent of an extracted gen-NNN folder.

## Generation policy

1. Generate 32,768 unique parameter proposals. Sample independent components, 2–5 block crosses and, when available, descendants of near-tied parents. The cheap lifting-line style proxy, two separate Gaussian kernel regressions and a novelty term prioritize meshes. One model uses up to 256 eligible finals. A weaker model uses only comparable 120-step observations from up to six previous generations. Neither substitutes a predicted score for a simulation.
2. Run 26 discovery slots. Start with 16 crosses, six underrepresented choices and four independent immigrants, including a vane candidate. With reliable local findings, up to six of the cross slots follow those findings. Priority limits apply to first choices. Disjoint fallback queues allow geometry rejections to change the realized mix. Prefer unrelated parents. Filters include straight parallel spar fit, control and propeller clearances, payload and duct checks, closed geometry, mesh quality, disk support and elevator motion. Standard checkMesh must pass. Extended concavity warnings alone are accepted and counted.
3. Evaluate center and elevator ±2° at 120 iterations. Promote 10–18 to 160 iterations, then 4–12 to the final panel, subject to availability. Near ties and a diversity rescue can widen the cut. Finalists add incidence ±0.5°, then a coupled correction in incidence, elevator and thrust using the observed derivatives and an analytic thrust column. CFD retests that point and allows one further correction. Each final condition checks settlement every 40 steps from 200 to 320. A fresh propeller source and power estimate are interpolated at the requested thrust.
4. Only after discovery, use same-fidelity screen associations and finalist differences from parents or nearby finalists to pick local hypotheses. Run six full-panel slots, normally two samples on each of three axes, or four plus two for a dominant signal. Near bounds use one-sided steps. Rebuild the entire aircraft for each sample. The boom station follows its tube in integrated architectures. An association alone cannot establish causality.
5. Fit local quadratics to the eligible anchor and at least two eligible variants. Save the slope, curvature, tested offsets and objective fits in the summary. Follow a bounded maximum or step beyond a rising endpoint only if the measured score gain exceeds both 0.25 points and the combined drift penalty. A proposed optimum earns no elite credit until tested. These are local, mesh-sensitive estimates.
6. Rank eligible trimmed trials, including successful refinement trials. Keep everyone within 1.5 points of the generation leader, expanded to at most 3 points using drift penalties, plus the historic incumbent for breeding. Numerical failures, untrimmed and provisional results cannot breed. If all fail, new proposals can still use broad screen evidence. Exhausted mesh alternatives or a failed numerical case can leave fewer than 32 results.

## Active design space and limits

The executable ranges and discrete choices are in `mesh/pop517.py`, `mesh/wing519.py`, `mesh/structure519.py`, `mesh/modules520.json` and `evolution.py`. Some geometries impose narrower joint limits. The main groups are

- Wing span 1,300–1,800 mm, chord 225–320 mm, taper, camber, incidence, washout, sweep, dihedral, curled tips, six section bases and six spanwise correction stations.
- Root blending and lid, three straight carbon tube mount layouts, tail reach and height, elevator, bridge, fairings, fin height, rudder chord and stock, elliptical, semi-elliptical, straight or tapered vertical surfaces.
- Variable pod with no duct, fairing, scoop, single or twin routes, configurable apertures, section shapes, routing and exit locations. The six archived dome treatments, including the smooth ramp, are fixed integrated modules. Their embedded camera and duct settings cannot be edited independently.
- Free-pod camera station −365 to +305 mm, recess 0–30 mm, zero, two or four vanes, vane station −355 to +310 mm, toe, sweep, length and height. Battery station −114 to −82 mm. Main battery 850 g and FPGA 500 g. Mass and CG are model estimates.
- Forward APC electric 12×8 or 12×10 two-blade map, both mirrored spin choices, 3–6.5 N per tractor. Rear 11-inch three-blade clearance, inactive in cruise. Estimated electrical power assumes 585 KV, 43.5 mΩ, 1 A no-load, 97% ESC and 40 W auxiliary load. See [propeller data](mesh/power/DATA.md).

The 55/25/20 score rewards force and moment balance, elevator derivative and deflection reserve, and estimated pack power. The support term penalizes angles outside 0–2°. Eligibility requires lift, axial and pitch errors including final drift within 1% weight, 0.15 N and 0.012 N·m, positive drag, a restoring pitch slope, elevator response with expected sign, settled conditions and resolved duct balance where applicable. Settlement uses the M5.34 windows. This measures local steady trim and an authority proxy. It does not certify gust tolerance, control dynamics, hover, endurance, FEA or airworthiness. Mirrored half-domain CFD omits yaw and lateral asymmetry. Particle trails use inverse-distance interpolation of steady cell velocities and can cross thin surfaces. The pressure view uses adjacent-cell kinematic pressure divided by 112.5 m²/s².

## Verification

Run `python3 -B M535/test535.py -v` with the native Python dependencies. The deterministic two-generation scheduler test substitutes an analytical response for the CFD and mesh workers. It covers 32,768 proposals per generation, 26+6 slot scheduling, restart, archives, variable parents, and gradient feedback. The trim and parabola fixtures have known solutions.

Linux workspace checks used real OpenFOAM v1912 meshes, Blood, and software Vulkan. The eight archived G025 startup and restart comparisons passed. A ducted 666,544-cell case produced identical four-step load and continuity histories when restarted after step two. [Startup comparison](startup.csv) records full-span native and FP64 OpenFOAM loads at the same powered point in N and N·m. Four iterations do not establish convergence. A second 690,674-cell candidate exercised the mesh fallback path. Both passed standard mesh checks with extended concavity warnings. CPU mesh generation took several minutes per accepted case here. There is no measured M1 Pro time for this expanded campaign. Apple Metal, the ARM64 Docker build and a complete physical generation require hardware verification.
