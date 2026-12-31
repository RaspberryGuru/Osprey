# G025 CPU measurements

These are repeatable calculations on a shared Linux x86-64 machine with a four-core CPU quota. They compare complete copies of the same powered G025 mesh at SIMPLE steps 240 and 245. Individual timings vary with host load. All time entries are milliseconds for one sweep, with 16 timed samples per kernel and width.

| OpenFOAM step | CPU workers | Scalar + assembly | Optimized combined | Median speedup | Total-time speedup |
|---|---:|---:|---:|---:|---:|
| 240 | 1 | 131.33 | 81.39 | 1.61× | 1.65× |
| 245 | 1 | 131.36 | 76.53 | 1.72× | 1.92× |
| 240 | 2 | 85.91 | 39.17 | 2.19× | 2.28× |
| 245 | 2 | 68.64 | 36.98 | 1.86× | 1.76× |
| 240 | 4 | 54.35 | 23.28 | 2.33× | 2.17× |
| 245 | 4 | 59.23 | 27.95 | 2.12× | 2.00× |

Both columns time Blood FP64 on the same CPU. The control combines the original scalar gradient implementation with the new convection kernel. It launches fresh threads for each operation. The optimized path reuses a bounded pool, fuses four gradients, reorders cells spatially and executes both operations per worker span. Total-time speedup divides the sum of the control timings by the sum of the optimized timings at a given width. These are warm timings after loading and repacking. OpenFOAM supplied the reference fields and advanced the original case five steps. These measurements do not establish a reduction in end-to-end OpenFOAM solve time.

At both steps, the spatial layout was selected. For two workers, fusing lowered median gradient time from 61.93 to 41.48 ms and from 57.83 to 36.07 ms. Reordering lowered it again to 28.28 and 25.01 ms. Thread reuse alone gave inconsistent gains.

With two ready jobs the trained plan chose two workers per job in both runs. At step 240 that beat both fixed controls, and at 245 it lost to the full-width single-slot control. For one or four ready jobs it reproduced a fixed assignment. Treat the scheduler as experimental. The queue runs on independent copies of the same inputs. Load, bandwidth contention and measurement variability can dominate small differences.

The seven relative L2 errors in each JSON cover the three spatial components of each of four gradient fields followed by the three components of the bounded convection result. The gradient checks use OpenFOAM postProcess. The convection comparison uses the method in tools/reference.txt. On all 446,280 cells in each snapshot the largest gradient error was 1.59e-13, the largest relative convection error was 5.82e-15 and the maximum absolute component error was 2.56e-8.

The archived Mac package contains the complete connected step-240 inputs and a sampled set of reference rows. The Linux development runs used the complete reference rows at both steps. All reported gains use the four-worker-limit Linux study. The code was cross-linked on Linux as a macOS ARM64 executable with Mach-O objects from Blood and an LLVM archiver and linker. The Mac launcher uses the native Apple tools instead. No Apple Silicon execution was available for this revision.

The additional package-linux-full.json is a smoke test of the distribution via sh run.sh full. It exercises widths up to six, even though the shared host has a four-core CPU quota. It checks all connected inputs with 98,304 direct reference rows and uses about 2 GiB peak process memory. This run verifies the launcher and the six-worker path. Do not infer Mac scaling from it. Running the C harness under ASan and UBSan passed full-row checks at both steps. That instrumentation covers C code, not the precompiled Blood archive. A deliberately corrupted convection reference was rejected without publishing a result.
