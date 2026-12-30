# Experiment 010 — Distributed MPI Environmental Wildfire Simulation

**Date:** 28 December 2026

**Phase:** Distributed-memory HPC implementation

**Proposed baseline tag:** `v0.4.0-mpi-environmental`

**Status:** Validated MPI computational and performance baseline.

The repository checkpoint is designated v0.4.0-mpi-environmental.

## 1. Objective

Implement a distributed-memory environmental wildfire simulation
using MPI while preserving the validated sequential and OpenMP
computational behaviour.

The implementation must support geographical initialization,
historical weather sampling, wind-dependent diagonal propagation,
synchronous state updates, persistent arrival records, distributed
output, and cross-platform execution.

## 2. Implementation

The MPI implementation introduces:

- `include/DomainDecomposition.hpp`
- `src/DomainDecomposition.cpp`
- `include/HaloExchange.hpp`
- `src/HaloExchange.cpp`
- `include/MPIEnvironmentalRunner.hpp`
- `src/MPIEnvironmentalRunner.cpp`
- `include/PortableGrid.hpp`
- `src/export_portable_grid_main.cpp`
- `src/mpi_environmental_sim_main.cpp`
- `src/mpi_weak_scaling_main.cpp`
- `scripts/reconstruct_mpi_geotiffs.py`
- `scripts/analyze_mpi_benchmarks.py`

MPI support is enabled through `WILDFIRE_ENABLE_MPI`.

The original sequential and OpenMP propagation implementation
remains unchanged.

## 3. Distributed architecture

The geographical domain is partitioned into contiguous row blocks.

Each MPI rank owns:

- Local environmental cells.
- Local current and next fire-state buffers.
- Local persistent arrival records.
- Eight directional propagation progress values per cell.
- Upper and lower ghost rows where applicable.

Static fuel and elevation halo data are exchanged during
initialization.

Dynamic fire-state halos are exchanged during every update using
blocking MPI_Sendrecv operations.

Environmental propagation reuses the validated EnvironmentalSpread
implementation rather than introducing an independent spread formula.

Global weather indices are reconstructed from the rank's global
row ownership.

Weather data and weather mapping currently remain replicated
across MPI ranks.

Collective validation and ignition-count reductions preserve
the synchronous simulation semantics.

## 4. Portable geographical representation

The WFGRID01 binary format contains:

- An eight-byte format signature.
- Two unsigned 64-bit dimensions.
- Two Float64 pixel dimensions.
- One UInt8 initial state per cell.
- One UInt8 fuel identifier per cell.
- One Float64 elevation per cell.

The binary representation is little-endian.

The distributed application reads its local row blocks directly
from the portable input.

Final fire states and arrival steps are written using collective
MPI file operations without gathering the complete grid on rank zero.

A separate Python utility reconstructs the four geographical
GeoTIFF products.

## 5. Historical geographical workload

| Property | Value |
|---|---:|
| Rows | 2456 |
| Columns | 3782 |
| Total cells | 9288592 |
| Initial burning cells | 157 |
| Initial unburned cells | 4702969 |
| Non-burnable cells | 72846 |
| Excluded cells | 4512620 |
| Simulation start epoch | 1714122000 |
| Simulated duration | 1800 seconds |
| CRS | EPSG:32644 |

The portable grid file contains 92885960 bytes.

Grid SHA-256:

349157534b37ad1922aaf53984dc61051864c0a3b9dde65606cf0e81414498f7

Weather SHA-256:

1fa5e28bf2a3571e9a3808221f3c5154717bbcb14190b7ba83ba5adedb04ba7b

## 6. Controlled numerical validation

Domain decomposition was tested over 8256 grid/process
configurations.

Halo exchange was tested with 1, 2, 3, 4 and 8 MPI ranks,
including uneven partitions and one-row-per-rank cases.

Controlled environmental tests validated:

- Exact current and next fire-state buffers.
- Persistent arrival records.
- Eight directional propagation progress values.
- Global weather-index mapping.
- Allowed and blocked diagonal boundary propagation.
- Collective invalid-weather rejection.
- Global ignition accounting.

The final MPI/GDAL regression passed all 24 CTest tests.

The combined Sequential/OpenMP/MPI/GDAL regression passed
all 25 CTest tests in 19.75 seconds.

## 7. Full geographical numerical equivalence

| Timestep | Updates | Final reached cells |
|---:|---:|---:|
| 30 seconds | 60 | 26880 |
| 15 seconds | 120 | 28744 |
| 10 seconds | 180 | 29449 |

The MPI outputs were compared against the validated sequential
and OpenMP reference outputs at matching timesteps.

| Validation category | Comparisons | Mismatches |
|---|---:|---:|
| 30-second binary equivalence | 185771840 | 0 |
| Finer-timestep binary equivalence | 297234944 | 0 |
| GeoTIFF reconstruction equivalence | 483006784 | 0 |
| Total repeated comparisons | 966013568 | 0 |

These counts represent repeated numerical comparisons,
not unique geographical cells.

All 52 reconstructed GeoTIFF files passed the tested pixel-value
and metadata equivalence checks.

The reconstructed geographical products are fire_state.tif,
arrival_time.tif, arrival_seconds.tif and initial_ignitions.tif.

## 8. PARAM Rudra deployment

The native Linux MPI application was compiled using GCC 12.3
and Open MPI 4.1.5.

The geographical simulation executed across two compute nodes
using four MPI ranks.

The compute-node CPU model reported by the execution environment
was Intel Xeon Gold 6240R, with two sockets and 48 physical
cores per node.

The verified communication configuration was:

- PML: ob1
- BTL: self,vader,tcp
- Core binding enabled

PARAM job 196443 completed successfully.

Both geographical output arrays matched the MacBook reference
SHA-256 checksums.

State array:

bc501812b40a24ed5ec8c32124080f02cd2f7fe0beecd3cf9251ab46e1da9de7

Arrival array:

84fb62d664981fafb4817a31c832f62576e73d6333c9b9bbbde5a17c3169d5b0

The validated outputs cover 46442960 bytes.

The cross-platform propagation runtime was 4.661631 seconds.

## 9. Deployment and benchmarking issues

An initial OpenFabrics warning motivated a controlled TCP
transport diagnostic.

The first 16-CPU benchmark requests exceeded the training
QoS CPU limit and were cancelled.

The confirmed QoS permits:

- Four CPUs per user.
- One GPU per user.
- Two nodes per user.
- Fifteen minutes maximum job wall time.

A subsequent benchmark failed because GNU time was absent
on the compute nodes.

A Python fork/exec/wait4 wrapper replaced the external utility,
providing Linux peak resident memory measurements.

The replacement wrapper passed compute-node preflight.

These issues concerned deployment and measurement infrastructure,
not the validated wildfire propagation algorithm.

## 10. Formal benchmark methodology

Strong scaling uses the fixed historical Nainital domain.

Weak scaling uses 524288 synthetic cells per rank, four initial
ignitions per rank, constant synthetic weather and repeated
environmental tiles.

Every configuration uses one warm-up and five measured runs.

Execution order alternates between ascending and descending
process counts.

Strong scaling exports are disabled during timing.

The complete campaign contains 60 executions:
50 measured executions and 10 warm-ups.

Successful formal SLURM jobs:

| Job | Experiment | Executions |
|---:|---|---:|
| 196498 | Single-node strong scaling | 18 |
| 196499 | Two-node strong scaling | 12 |
| 196503 | Single-node weak scaling | 18 |
| 196504 | Two-node weak scaling | 12 |

All four jobs completed with exit code 0:0.

## 11. Strong scaling results

The reference is the median runtime of one MPI rank
on PARAM, not the native sequential executable.

| Nodes | Ranks | Median seconds | Speedup | Efficiency |
|---:|---:|---:|---:|---:|
| 1 | 1 | 13.574181 | 1.0000 | 100.00% |
| 1 | 2 | 7.716304 | 1.7592 | 87.96% |
| 1 | 4 | 4.841838 | 2.8035 | 70.09% |
| 2 | 2 | 7.495664 | 1.8109 | 90.55% |
| 2 | 4 | 4.664159 | 2.9103 | 72.76% |

The best measured configuration reduces propagation runtime
by 65.64 percent.

![Strong scaling runtime](010_evidence/figures/strong_scaling_runtime.png)

![Strong scaling speedup](010_evidence/figures/strong_scaling_speedup.png)

![Parallel efficiency](010_evidence/figures/strong_scaling_efficiency.png)

## 12. Weak scaling results

| Nodes | Ranks | Global cells | Median seconds | Efficiency |
|---:|---:|---:|---:|---:|
| 1 | 1 | 524288 | 1.364507 | 100.00% |
| 1 | 2 | 1048576 | 1.414430 | 96.47% |
| 1 | 4 | 2097152 | 1.465191 | 93.13% |
| 2 | 2 | 1048576 | 1.381070 | 98.80% |
| 2 | 4 | 2097152 | 1.444784 | 94.44% |

Every rank reached exactly 252 cells.

The four-rank, two-node workload is four times larger than
the baseline while its runtime increases by only 5.88 percent.

![Weak scaling runtime](010_evidence/figures/weak_scaling_runtime.png)

![Weak scaling efficiency](010_evidence/figures/weak_scaling_efficiency.png)

## 13. Memory scalability

| Nodes | Ranks | Median max rank RSS MiB | Median sum rank peaks MiB |
|---:|---:|---:|---:|
| 1 | 1 | 961.09 | 961.09 |
| 1 | 2 | 536.38 | 1072.63 |
| 1 | 4 | 326.24 | 1299.00 |
| 2 | 2 | 536.42 | 1072.77 |
| 2 | 4 | 324.64 | 1298.01 |

Maximum rank peak RSS decreases by approximately 66.22 percent
in the best distributed configuration.

The sum of rank peak RSS values increases because not all
application memory is distributed.

The sum of individual process peaks is not necessarily the
simultaneous peak memory consumption of the entire application.

The weak scaling maximum rank peak RSS remains approximately
62 to 63 MiB across the tested configurations.

![Strong scaling memory](010_evidence/figures/strong_scaling_memory.png)

![Weak scaling memory](010_evidence/figures/weak_scaling_memory.png)

## 14. Statistical reproducibility

All ten configurations exhibit coefficients of variation
below 0.6 percent.

Detailed measured values and statistical summaries are retained
in the Experiment 010 evidence directory.

![Strong scaling variability](010_evidence/figures/strong_scaling_variability.png)

![Weak scaling variability](010_evidence/figures/weak_scaling_variability.png)

## 15. Limitations

- Formal PARAM experiments are restricted to four CPUs
  and two nodes.
- InfiniBand performance was not established.
- Communication uses blocking halo exchanges.
- Historical weather data remains replicated.
- Weak scaling uses repeated isolated synthetic tiles.
- Active fire propagation across tile boundaries is excluded
  from the weak scaling workload.
- Strong scaling validates aggregate correctness during timed runs.
  Separate experiments establish exact geographical equivalence.
- Different nodes may have different memory bandwidth contention
  and background activity.
- Observed placement-related improvements cannot be attributed
  solely to network communication.
- Computational reproducibility does not establish physical
  wildfire forecasting accuracy.
- Environmental spread calibration remains experimental.

## 16. Conclusion

The distributed environmental wildfire simulation successfully
reproduces the validated reference outputs and executes across
multiple physical PARAM compute nodes.

MPI correctness, geographical integration, cross-platform
reproducibility, strong scaling and weak scaling have been
demonstrated within the authorized experimental resource limits.

The next development phase introduces CUDA as a separate
execution implementation.

## CPU runner closure - 2026-12-30

A follow-up runner integration checkpoint was completed
without changing the validated MPI computational engine.

Three corrections:

1. Historical log validation reads Final burning cells,
   checks the completed update count and requires the
   MPI historical correctness marker.
2. Sequential and OpenMP exporters create their own
   output directories. Only the MPI parent output
   directory is created beforehand.
3. MPI GeoTIFF reconstruction uses the sequential
   fire_state.tif raster as its geographical reference.

Twelve permanent Python regression cases passed.
The combined CTest configuration passed 26/26 entries.

The uninterrupted historical demonstration completed
60 updates over 1,800 simulated seconds.

Geographical equivalence:

- Raster pixels: 9,288,592.
- Compared arrays per parallel backend: 4.
- Parallel backends: 2.
- Total comparisons: 74,308,736.
- Numerical mismatches: 0.
- Historical reached cells: 26,880.

Local demonstration propagation runtimes:

| Backend | Workers | Seconds |
| --- | ---: | ---: |
| Sequential | 1 | 7.722693 |
| OpenMP | 1 | 7.702727 |
| OpenMP | 2 | 4.396238 |
| OpenMP | 4 | 2.776135 |
| MPI | 1 | 8.105924 |
| MPI | 2 | 4.534440 |
| MPI | 4 | 2.813521 |

OpenMP four-thread speedup: 2.782x relative to sequential.

MPI four-rank speedup: 2.881x relative to one MPI rank.

MPI weak-scaling efficiency at four ranks: 94.73%.

These single-measurement local demonstration results
supplement rather than replace the formal Experiment
010 benchmark results.

Preserved evidence: 010_runner_evidence/
