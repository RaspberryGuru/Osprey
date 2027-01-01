# G025 numerical replay · SCREEN_PASS

The workspace ran a fresh Blood reference and a continuous browser replay on Linux using Chromium with the SwiftShader software adapter. The FP64 controls are archived OpenFOAM v1912 data. The comparison concerns one prescribed powered condition. These Linux timings cannot establish a Mac speedup.

The continuous G025 trajectory used the pressure lane for 320 SIMPLE steps from uniform inflow. Blood recomputed the residual on the returned FP32 field. 320 of 320 steps passed. GPU gradient calls numbered 10 for pressure and 10 for velocity. The adaptive path uses native gradients between GPU probes when native calls are faster. Peak relative L2 difference at a paired probe was 1.73e-07.

## Means over steps 241–320

| Quantity | OpenFOAM | Native Blood | Hybrid | Hybrid minus OpenFOAM | Limit |
|---|---:|---:|---:|---:|---:|
| Lift (N) | 39.95314545 | 39.95332184 | 39.95386915 | 0.00072370 | 0.10000000 |
| Drag (N) | 8.73826702 | 8.73787855 | 8.73818778 | -0.00007924 | 0.05000000 |
| Pitch (N·m) | 0.11510619 | 0.11498680 | 0.11505547 | -0.00005072 | 0.00400000 |
| Cm | 0.00925110 | 0.00924150 | 0.00924702 | -0.00000408 | 0.00050000 |

The first 80 pressure solves averaged 8.53 GPU cycles per step. The final 80 averaged 5.46. The final 80 minus preceding 80 changes in lift, drag and moment were -0.00225387 N, -0.000211 N and +0.0002234 N·m. Maximum continuity metric over the last 80 was 2.22e-06. Pressure misses by step were none.

The two short checks covered steps 1–4 and the restart at 241–244 with adaptive routing and with both gradients forced onto WebGPU. Both returned SAMPLE_OK. The browser checks include 15 invalid PT01 request tests. A separate fresh native replay reproduced the archived FP32 Blood load columns within 1e-8 absolute. The numerical replay preceded the final display and timing instrumentation. The pressure algorithm and full-run routing are unchanged.

See [hybrid.csv](hybrid.csv) and [g025_wave.csv](../g025_wave.csv). Passing agreement at one set point does not validate trim, wake structure, ordering among candidates or physical performance.
