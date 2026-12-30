# Experiment 011 - CUDA environmental wildfire simulation

## Status and objective

Completed on 2026-12-30: CUDA implementation, synthetic and historical
computational validation, formal benchmarking, and live/evidence workflow
integration. The objective was to accelerate the existing environmental model
without changing its validated computational behaviour.

CPU integration baseline: `7ecf0181ed74b1c73e060955a53a8e7924286da0`.
Existing tracked CPU computational sources were preserved.

## Implementation

Target-owned parallel GPU propagation maintains independent directional progress,
read-only current state during each synchronous update, separate state commit,
and persistent arrival times. Weather sampling reuses the host implementation.
The CUDA application consumes portable geographical grid and weather binaries
and writes raw state and arrival arrays. The portable sequential application
uses the existing CPU environmental runner with the same input/output contract.

Validated direct NVCC compilation uses double precision, `--fmad=false`,
`--prec-div=true`, `--prec-sqrt=true`, `--ftz=false` and `-arch=sm_80`.

## Historical workload

| Parameter | Value |
|---|---:|
| Rows | 2456 |
| Columns | 3782 |
| Cells | 9288592 |
| Initial burning | 157 |
| Initial unburned | 4702969 |
| Excluded | 4512620 |
| Non-burnable | 72846 |
| Start epoch | 1714122000 |
| Timestep (s) | 30 |
| Duration (s) | 1800 |
| Updates | 60 |
| Newly ignited | 26723 |
| Final burning | 26880 |
| Final unburned | 4676246 |

## Execution environment

PARAM Rudra: compile on login02, execute on rdgpu01 through Slurm.
Intel Xeon Gold 6240R, NVIDIA A100 80GB PCIe, GCC 12.3.0, NVCC 12.3.52,
driver 545.23.06, sm_80, and Python 3.6.8 for the live runner.
CMake was unavailable in the tested environment; direct compilation was
independently reproduced with the permanent build script.

## Synthetic correctness

Job 196870 passed all tests: 840072 exact discrete comparisons and 3360288
directional progress comparisons (4200360 total). Maximum absolute progress
error was 7.10543e-15 m, below the 1e-8 m tolerance. Discrete mismatches were zero.
The suite covers independent physical arrival, no same-step cascading,
invalid-input rejection, multiple grid sizes and block sizes 128, 256 and 512.

## Historical equivalence

Job 196876 completed all 60 updates. All outputs below had zero mismatches.

| Output | Comparisons |
|---|---:|
| Raw fire state | 9288592 |
| Raw arrival timestep | 9288592 |
| Fire-state GeoTIFF | 9288592 |
| Arrival-time GeoTIFF | 9288592 |
| Arrival-seconds GeoTIFF | 9288592 |
| Initial-ignitions GeoTIFF | 9288592 |
| Total | 55731552 |

The two raw arrays were byte-identical to MPI; the four rasters matched
sequential values, shape, CRS, affine transform, dtype and NoData metadata.

State SHA-256:
`bc501812b40a24ed5ec8c32124080f02cd2f7fe0beecd3cf9251ab46e1da9de7`

Arrival SHA-256:
`84fb62d664981fafb4817a31c832f62576e73d6333c9b9bbbde5a17c3169d5b0`

## Formal performance

Job 196884: one warmup and five measured executions per backend, alternating
execution order, identical inputs, same node, Release-style O3 compilation.
All twelve executions matched the reference output hashes.

| Metric | Sequential median (s) | CUDA median (s) | Speedup |
|---|---:|---:|---:|
| Propagation | 12.267342 | 0.061908 | 198.154390 |
| Simulation loop | 12.267555 | 0.061996 | 197.876557 |
| Application wall time | 13.620 | 1.590 | 8.566038 |

Propagation reduction: 99.495343%. Application reduction: 88.325991%.
Propagation includes associated host operations; it is not isolated GPU kernel
time. Application timing includes setup, propagation, audit and output.

## Universal runner and independent deployment

The CPU-compatible MacBook build passed 27/27 CTest entries, including the
14-case Python CUDA workflow suite. The evidence workflow compared 111463104
raster values with zero mismatches and verified reference hashes covering
18577184 additional raw values. These are overlapping representations, not
independent wildfire observations.

Job 196913 independently rebuilt all three executables using the permanent
script, repeated synthetic tests, and executed fresh CPU and GPU simulations.
Raw reference mismatches: zero. The report identifies LIVE_CUDA_EXECUTION.

| Single-run metric | Sequential (s) | CUDA (s) |
|---|---:|---:|
| Propagation | 12.266431 | 0.061986 |
| Application wall time | 13.642079 | 1.584397 |

These timings corroborate but do not replace the formal benchmark medians.

## Evidence and limitations

See [Experiment 011 evidence](011_cuda_evidence/README.md) and
[deployment instructions](../CUDA_DEPLOYMENT.md). Original arrays, rasters
and archives remain external; selected reports and checksums are in Git.

Performance applies to this workload and hardware. Exclusive allocation and
fixed CPU affinity were not explicitly enforced. CUDA-enabled CMake remains
unverified, although CPU-only CMake and direct PARAM builds passed.
The evidence/live workflows are tied to the validated historical input and
reference hashes. Computational equivalence does not establish physical
calibration, real-world forecasting accuracy or operational emergency readiness.
