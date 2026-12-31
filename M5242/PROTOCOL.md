# Pillow Talk 01 · PT01

PT01 is a local command and completion protocol between a CPU producer and a compute adapter. Its purpose is to reduce communication by naming resident resources, sending exact updates and choosing where reductions finish. It has no confidentiality, cryptographic or network function.

## Contract

A session creates a channel for one resource bundle and one mesh epoch. The adapter registers an immutable set of operations, binding layouts, result lengths and batch boundaries before timing. Operation IDs are scoped to that bundle. A new device session starts with an empty registry. In this benchmark there is one verified G025 mesh per run. The control tests also exercise a second epoch. A changed mesh requires a new epoch and bindings. The application owns invalidation and the exact resource identity. A changed pressure matrix requires a new coefficient binding or full replacement even on identical topology. The field, iteration state and wake never carry between airframes.

Each request is eight little-endian u32 words followed logically by zero or more typed array views. The 32-byte record is checked in host memory. Only the payloads are uploaded by the WebGPU adapter. Physical bus traffic may differ. All values in the compute path use FP32. Array counts fit in u32.

| Byte | Request | Successful completion |
|---:|---|---|
| 0 | PT01 magic, 0x31305450 | PA01 magic, 0x31304150 |
| 4 | Bundle-local operation | Echoed operation |
| 8 | Sequence starting at 1 | Echoed sequence |
| 12 | Mesh epoch | Echoed epoch |
| 16 | Resource bundle handle | Echoed handle |
| 20 | Expected revision, initially 0 | Committed revision |
| 24 | Logical item count | Bytes uploaded |
| 28 | Total typed payload bytes | Bytes read back |

Exactly one request may be outstanding per channel. Completion advances both the revision and sequence, including for read-only operations. Revision identifies the ordering of all operations on that bundle. Independent channels can run in flight. The normal caller builds a frame immediately before submission. An external producer must retain the revision it used to prepare a patch and submit the original header to Channel.send. Never restamp an old edit with the latest revision.

The receiver checks magic, length, operation, expected sequence, epoch, handle, revision, count, declared bytes, array types and exact sizes. The application keeps topology views immutable. A malformed request fails before dispatch. Failure after submission poisons the channel. Acknowledgment follows queue completion or mapped readback and any requested CPU reduction. WebGPU asynchronous validation errors invalidate the benchmark at the group boundary. Do not use a result until that error scope is clear. Device loss or sequence exhaustion requires a fresh session. No automatic retries or partial merges. A plan that relies on a resident mirror initializes it before accepting edits.

## Data contracts in this benchmark

| Channel | Local IDs | Behavior |
|---|---|---|
| I/O | 1–5 | Upload and fence, read, round trip, empty submission, four device triads |
| Signed dot | 1–5 | Return products, sums per 128 or per 1,024, one scalar, or refresh both inputs and return a scalar |
| Positive dot | 6 on dot channel | p dot p with a scalar response |
| Pressure | 1–3 | Full CSR plus p, resident CSR plus p, indexed p edits with a dedicated mirror |
| Gradient | 1–3 | Resident and wait, resident and read, refresh field and read |
| Pressure block | 1–2 | One batch or eight submissions with step waits, both starting at zero |
| Duct | 1 | Independent 40-step convergence control |

CSR contains row offsets, column IDs, directed weights and a ground term. Rows evaluate ground[i] times p[i] plus the sum of weight times (p[i] minus p[j]). The symmetric graph is stored in both directions for independent row gathers. Zeros outside the graph take no space. A pressure edit is one u32 element index followed by the exact IEEE-754 bits of its new value. Indices must be strictly increasing, unique and in range. A separate scatter dispatch precedes each matrix action. Packing and validation are timed. The known dirty list is prepared in advance. The byte break-even is 50% changed entries. Measure the latency crossover separately.

The signed dot uses resident inputs unless specified. Blood finishes product and partial reductions using 32-value blocks and compensated accumulation. WGSL uses workgroups of 128 lanes. Each tiled lane reads at most eight values. A full device reduction recursively reduces partials and returns one FP32 scalar. Block PCG keeps recurrence scalars on the device. The one- and eight-submission paths have identical arithmetic and the same final readback.

## Safeguards

PT.test injects 15 invalid requests or edit sets including every corrupt header word, length mismatch, out-of-range and duplicate indices, a busy channel, replay, epoch mismatch and retirement. The adapter checks every matrix result against a double-precision calculation and verifies the final patch mirror bit for bit. It exposes no generic shader compilation endpoint or remote file API. Use trusted local code and data. This benchmark does not implement fault-tolerant production scheduling.
