# Wildfire HPC — Validation register

## Categories and status

Software correctness, numerical consistency, numerical sensitivity, independent predictive validation and operational suitability are distinct. Engineering checks do not establish physical prediction accuracy.

| Experiment | Primary evidence |
|---|---|
| 001–002 | Sequential cellular simulation |
| 003 | Independent multi-source BFS arrival/state verification |
| 004 | Geographical output and read-back |
| 005 | Weather mapping and Python–C++ reference comparison |
| 006 | Controlled environmental spread-rate checks |
| 007 | Controlled physical edge accumulation |
| 008 | Integrated geographical environmental simulation and sensitivity |

Original reports remain authoritative for their own workloads.

## Experiment 008

| Check | Reported result |
|---|---|
| Int16 reader and synthetic environmental initialization | Passed |
| Full-grid DEM examination | 9,288,592 cells; aggregate reference agreement |
| Missing valid-domain elevation | 0 |
| Geographical raster test functions after initializer extension | 41 |
| Full-grid environmental property comparisons | 120,751,696; 0 mismatches |
| Repeated Python–C++ weather reference comparisons | 9,891; 0 mismatches |
| Full-domain weather samples | 291,334,292 |
| Field finiteness checks | 2,622,008,628 |
| Nonfinite weather, invalid humidity, rotation magnitude failures | 0 each |
| Initial ignition weather coverage | 157/157 |
| Physical smoke test | Passed; 18 new cells |
| Full historical propagation | 60 updates at 30 s; passed internal audits |
| Synthetic physical output | Passed |
| Full export pixel read-back, three runs | 111,463,104; 0 mismatches |
| Python raster relationship checks | Passed for three configurations |
| Numerical sensitivity | Three pairs compared |
| Output checksums | 12 verified |
| Latest reported geographical suite | 13/13 |
| Latest reported standard suite | 10/10 |

CTest executions, internal test functions, numerical comparisons, pixel checks and field checks are distinct units. Do not sum them into a scientific accuracy score.

## Numerical invariants

The driver validates state accounting, non-burnable and excluded geographical states, first-arrival range and sentinels, original ignition persistence, cumulative ignition accounting and physical elapsed time. The writer verifies alignment and read-back. Python checks state, step/seconds conversion, domain and ignition relationships and cross-configuration seed/barrier agreement.

These checks are not an independent reimplementation of the full physical propagation trajectory. Reproduction of reported checkpoint counts does not prove full-array deterministic repeatability.

## Numerical sensitivity

| Pair (s) | IoU | Arrival MAE (s) | Maximum absolute difference (s) |
|---|---:|---:|---:|
| 30 vs 15 | 0.935151684 | 56.835872 | 255 |
| 30 vs 10 | 0.912764440 | 75.717547 | 310 |
| 15 vs 10 | 0.975590712 | 20.963086 | 105 |

Arrival statistics exclude identical initial seeds and compare only commonly reached cells; spatial differences are reported separately. The finer run is not ground truth. Numerical convergence has not been established.

## Pending

- Final checkpoint regression and staged archive verification.
- Independent geographical-scale propagation verification and repeated full-array equivalence.
- Further timestep refinement and scientific parameter calibration.
- OpenMP and MPI equivalence before performance evaluation.
- Independent observed historical fire extent and arrival validation, uncertainty characterization.
- Critical asset exposure verification and operational suitability.

No reliable real-world evacuation timing, calibrated prediction or operational alert claim is supported by these results.

## Evidence

[Experiment 008](experiments/008_geographical_environmental_simulation.md), [pairwise comparison](experiments/008_evidence/tables/pairwise_comparison.csv), [evidence checksums](experiments/008_evidence/provenance/evidence_checksums.json), [benchmark records](BENCHMARKS.md).

## Experiment 009 - OpenMP validation

- Sequential geographical regression: 13/13 passed.
- OpenMP geographical regression: 14/14 passed.
- Controlled equivalence: 1, 2, 4 and 8 threads.
- Discovery and computation worker exception tests passed.
- Geographical equivalence: 30, 15 and 10-second timesteps.
- Combined geographical comparisons: 668,778,624.
- Observed geographical mismatches: zero.

Engineering numerical correctness does not establish
real-world predictive wildfire accuracy.

See [Experiment 009](experiments/009_openmp_environmental_simulation.md).

## Experiment 010 - MPI validation

- Balanced domain decomposition: 8,256 configurations.
- Halo exchange: 1, 2, 3, 4 and 8 MPI ranks.
- Controlled environmental equivalence across MPI boundaries.
- Collective invalid-weather rejection.
- Persistent arrival and directional progress validation.
- Historical geographical equivalence at 30, 15 and 10 seconds.
- Binary comparisons: 483,006,784.
- Reconstructed GeoTIFF comparisons: 483,006,784.
- Total repeated geographical comparisons: 966,013,568.
- Numerical mismatches: zero.
- GeoTIFF products reconstructed: 52.
- Native PARAM two-node execution: passed.
- MacBook/PARAM output SHA-256 equivalence: passed.
- MPI/GDAL regression: 24/24.
- Combined OpenMP/MPI/GDAL regression: 25/25.
- Formal PARAM benchmark numerical accounting: 60/60.

These results supersede earlier pending OpenMP and MPI
engineering validation entries.

Repeated comparisons include overlapping and derived
geographical values, not unique geographical cells.

Still outstanding: CUDA numerical equivalence, independent
observed fire extent and arrival validation, scientific spread
calibration, uncertainty characterization and operational
decision-support validation.

See [Experiment 010](experiments/010_mpi_environmental_simulation.md).

## CPU runner closure - 2026-12-30

The combined Release configuration successfully passed
all 26 CTest entries, including 12 Python runner cases.

The uninterrupted CPU demonstration compared four
geographical rasters from OpenMP and MPI against
the sequential reference:

- fire_state.tif
- arrival_time.tif
- arrival_seconds.tif
- initial_ignitions.tif

Each raster contained 9,288,592 pixels.

Eight comparison records produced 74,308,736 numerical
comparisons with zero mismatches. Raster shape, CRS,
transform and data type checks also passed.

Historical reached cells: 26,880.

The demonstration completed ten performance
configurations with one warmup and one measured
execution per configuration.

These results establish computational equivalence
for the tested workload, not physical predictive accuracy.

No C++ simulation implementation or MPI baseline
behaviour was changed.

Evidence: experiments/010_runner_evidence/
