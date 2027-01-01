# M5.26 validation

The Linux test exercised the actual browser code on Chromium with the SwiftShader software adapter. These results test arithmetic, export, queueing and synchronization. They do not establish a hardware speedup. Use the Mac full run for the 2× decision. The workspace had concurrent validation jobs, so its raw timings are diagnostic only.

## First pressure solve on G025

The test uses the 450,532-cell half-domain from the prior powered validation at 15 m/s. A second first-step replay sets disk acceleration to zero. The two assembled right-hand sides differ by 4.356% relative L2. The matrix weights and outlet contributions match exactly. All comparisons start with zero pressure.

| Case | Native cycles | WebGPU cycles | Native residual | WebGPU residual | Relative pressure difference from native |
|---|---:|---:|---:|---:|---:|
| Powered | 18 | 23 | 9.220e-5 | 7.227e-5 | 1.278e-5 |
| Motor off | 18 | 23 | 9.213e-5 | 7.172e-5 | 1.291e-5 |

The two smoothers have different convergence rates. Both satisfy the same relative L2 threshold. Each GPU run checks the true residual after batches, and a separate host-side FP64 calculation audits the returned vector. Inspect the traces in [the full run](linux-full.json).

## OpenFOAM v1912 FP64 replay

The original GAMG pressure settings were tolerance 1e-7 and relTol 0.01. The powered replay reproduced the archived first-step GAMG log, including the final normalized residual of 0.00678207326656. The tighter replay used tolerance 1e-10 and relTol 1e-7, leaving velocity and turbulence settings unchanged. All four pressure files were reproduced byte-for-byte in clean directories. Fresh force files were checked against the corresponding solver logs.

| Case | OpenFOAM cycles, original → tight | Pressure difference, original → tight |
|---|---:|---:|
| Powered | 8 → 24 | 0.23995% → 0.00149% |
| Motor off | 8 → 24 | 0.23809% → 0.00144% |

Differences are relative L2 of the WebGPU field against OpenFOAM pressure after reversing its 0.3 relaxation. The large reduction when changing only the reference tolerance indicates that the reference stopping point accounts for most of this particular discrepancy. This does not establish that tighter linear tolerances eliminate spatial or turbulence-model errors.

## First-step loads

An offline capture substituted the WebGPU pressure vector at the M5.23 pressure solve boundary. The replay checked matching matrix weights, outlet contributions and RHS before applying Blood's flux, velocity, turbulence and force calculations. These are signed differences of full-span startup loads, hybrid minus tight OpenFOAM.

| Case | Lift (N) | Drag (N) | Pitch about CG (N m) |
|---|---:|---:|---:|
| Powered | −0.000313 | +0.00000531 | +0.0000514 |
| Motor off | −0.000295 | +0.00000370 | +0.0000488 |

[Detailed replay measurements](replay.json) include both original and tight references. No steady-state lift, drag, pitch or endurance claim follows from the first step. A later integrated test must include multiple outer steps, new coefficients, nonzero initial fields and force histories.
