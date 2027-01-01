# G025 native WebGPU replay · SCREEN_PASS

A Linux x86-64 run used wgpu 0.31.1 with Mesa llvmpipe on Vulkan. This is a software implementation of WebGPU. It exercises the device code and cannot establish M1 Pro timing.

The solver ran continuously from uniform inflow for 320 SIMPLE steps on the 450,532-cell G025 powered half mesh. The controls are the [archived OpenFOAM v1912 FP64 outputs](../../M527/g025_wave.csv) for this same condition. [Device force and pressure history](resident.csv) includes the original transient.

## Steps 241–320

| Quantity | OpenFOAM FP64 | Native WebGPU FP32 | Difference | Limit |
|---|---:|---:|---:|---:|
| Lift (N) | 39.95314545 | 39.95399553 | +0.00085008 | 0.100000 |
| Drag (N) | 8.73826702 | 8.73811278 | -0.00015424 | 0.050000 |
| Pitch (N m) | 0.11510619 | 0.11505740 | -0.00004880 | 0.004000 |
| Cm | 0.00925110 | 0.00924718 | -0.00000392 | 0.000500 |

The last window minus the preceding 80-step mean was -0.0020884 N lift, -0.0003783 N drag and +0.0001801 N m pitch. The maximum late continuity metric was 2.88e-06. Differences are larger during startup. The largest absolute differences over all 320 steps were 1.6962 N, 0.7836 N and 0.1943 N m. A late-window pass does not imply matching trajectories at each step.

The pressure test passed on 320 of 320 steps. Independent Blood residual and gradient probes ran at 1, 4, 80, 160, 240 and 320. Peak relative L2 error for limited gradients was 1.71e-07. Excluding setup and probes, the application transferred a median 6,200 bytes per step, with a range of 6,164 to 6,208. These counts exclude driver-internal copies and shader memory traffic.

## Other checks

The continuous trace was captured through a direct Engine harness before the final report instrumentation. The standalone launcher also passed the short control, parallel Blood and device sample checks. That separate quick run included additional direct checks of pressure and viscous loads against Blood and pressure moments against precomputed coefficients on identical fields. The largest absolute pitch difference in that pressure-only check was 1.79e-06 N m. The full launcher includes these additional field downloads on its probe steps. Their bytes are absent from the direct harness trace.

One- and four-worker Blood loads matched at steps 1, 2, 241 and 242 in the CPU spot check. All four geometry edits matched fresh active tiles bit for bit. The camera rebuilt 7/658 tiles, the duct and fins 29/662, the elevator and rudder 11/658, and the span and tip edit 504/622. No CFD state was copied between mutations. The geometry test is separate from the fixed-mesh replay.
