# Experiment 009 - OpenMP environmental wildfire simulation

Documentation date: 2026-12-28

Status: OpenMP implementation, numerical validation and
formal performance benchmarking completed.
Repository checkpoint pending until remote verification.

Physical model calibration: EXPERIMENTAL.

## 1. Objective

Accelerate the validated sequential geographical wildfire
simulation using OpenMP while preserving the physical spread
equations, environmental inputs, directional progress,
persistent arrival records and synchronous state updates.

Sequential reference:

- Tag: v0.2.0-sequential-environmental
- Commit: d2993470c040aa248e8716b681e763a50a7f8431

## 2. Development stages

| Stage | Completed work |
|---|---|
| 009-A | OpenMP and MPI toolchain smoke tests |
| 009-B | Independent parallel candidate computation |
| 009-C | Full geographical OpenMP integration |
| 009-D | Parallel full-grid traversal optimization |
| 009-E | Worker exception tests and formal benchmarking |
| 009-F | Finer-timestep equivalence and evidence archival |

MPI toolchain tests do not constitute an implemented MPI solver.

## 3. Implementation architecture

OpenMP is optional and controlled through the CMake option
WILDFIRE_ENABLE_OPENMP, disabled by default.

Runtime selection uses WILDFIRE_EXECUTION_MODE with values
sequential or openmp. Sequential remains the default.

The implementation contains four parallel regions:

1. Row-based candidate discovery.
2. Candidate directional spread calculation.
3. Current-to-next state-buffer preparation.
4. First-arrival-time recording.

Static scheduling assigns independent work to threads.
Candidate discovery uses independent row-local storage.

Weather-provider calls remain sequential and are performed
in deterministic row-major order.

Each candidate owns its eight incoming-edge progress values.
Indexed pending updates avoid concurrent vector insertion.

An integer OpenMP reduction combines ignition counts.

Worker exceptions are captured and rethrown before staged
propagation updates are committed.

The final buffer swap and timestep increment remain sequential.

## 4. Controlled numerical correctness

Controlled grid: 31 x 37 = 1,147 cells.

Four OpenMP thread configurations execute 120 updates each.

Compared cell properties:

- Current state.
- Next-buffer state.
- Arrival timestep.
- Physical arrival seconds.
- Eight directional progress values.

Completed-update comparisons: 6,606,720.

Including initial and rejected-weather states: 6,716,832,
excluding aggregate checks and targeted exception tests.

Observed numerical mismatches: zero.

The targeted discovery-worker and directional-computation
exception tests preserve the complete compared state.

Sequential geographical regression: 13/13 passed.
OpenMP geographical regression: 14/14 passed.

## 5. Geographical validation

Study region: Nainital, Uttarakhand, India.

Grid: 2456 x 3782 = 9,288,592 cells.

Initial historical ignition cells: 157.
Historical start epoch: 1714122000.
Simulated duration: 1800 seconds.

| Timestep (s) | Updates | Final reached cells |
|---:|---:|---:|
| 30 | 60 | 26,880 |
| 15 | 120 | 28,744 |
| 10 | 180 | 29,449 |

All tested OpenMP configurations reproduce the corresponding
sequential reference outputs exactly in numerical value.

| Experiment | Comparisons | Mismatches |
|---|---:|---:|
| 009-C | 185,771,840 | 0 |
| 009-D | 185,771,840 | 0 |
| 009-F | 297,234,944 | 0 |
| Total | 668,778,624 | 0 |

Four geographical output arrays were compared:

- fire_state.tif
- arrival_time.tif
- arrival_seconds.tif
- initial_ignitions.tif

Dimensions, CRS, transform, data type, NoData and selected
physical metadata were also verified.

These are repeated pixel-value comparisons, not unique pixels.
Final geographical outputs were compared rather than every
internal directional progress value at every geographical step.

## 6. Performance optimization

Experiment 009-C parallelized candidate computations only.
Propagation runtime remained approximately 7.53 seconds.

Experiment 009-D parallelized the major full-grid traversals.

Its preliminary eight-thread propagation speedup was 3.9180x.

Formal repeated measurements supersede these preliminary
single-run timing observations.

## 7. Benchmark methodology

Platform: Apple M1, ARM64, 8 CPU cores, 8 GiB RAM.
Compiler: Homebrew Clang 23.1.7.
OpenMP: 5.1.
GDAL: 3.13.3.
Build configuration: Release.

Five configurations: sequential and OpenMP 1, 2, 4, 8 threads.

One warm-up and ten measured executions per configuration.

Total executions: 55.
Measured executions: 50.
Excluded warm-ups: 5.

Fixed workload: 9,288,592 cells and 60 updates.
Physical timestep: 30 seconds.
Geographical export: disabled.

Configuration ordering is randomized within each repetition
using seed 904.

Median propagation runtime is the primary performance metric.

The machine was on battery power at 45 percent when the
benchmark started. Thermal effects, affinity and external
machine activity were not fully controlled.

## 8. Formal performance results

| Configuration | Median (s) | Mean (s) | SD (s) | CV (%) | Speedup | Efficiency (%) |
|---|---:|---:|---:|---:|---:|---:|
| sequential | 7.745488 | 7.754307 | 0.016378 | 0.211 | 1.0000 | 100.00 |
| openmp_t1 | 7.716354 | 7.725478 | 0.021809 | 0.282 | 1.0038 | 100.38 |
| openmp_t2 | 4.397557 | 4.409551 | 0.029958 | 0.679 | 1.7613 | 88.07 |
| openmp_t4 | 2.779516 | 2.780918 | 0.006801 | 0.245 | 2.7866 | 69.67 |
| openmp_t8 | 1.888080 | 1.906216 | 0.033022 | 1.732 | 4.1023 | 51.28 |

Eight-thread median propagation runtime:

- Sequential: 7.745488 seconds.
- Parallel: 1.888080 seconds.
- Speedup: 4.1023x.
- Runtime reduction: 75.6235 percent.
- Parallel efficiency: 51.2789 percent.

![Propagation runtime](009_evidence/figures/01_propagation_runtime.png)

![Strong scaling](009_evidence/figures/02_strong_scaling.png)

![Parallel efficiency](009_evidence/figures/03_parallel_efficiency.png)

![Runtime distribution](009_evidence/figures/04_runtime_variability.png)

## 9. Memory and end-to-end performance

Median maximum RSS:

- Sequential: 957.2109 MiB.
- OpenMP eight threads: 957.6250 MiB.

RSS is resident process memory, not total allocated memory
or the macOS peak memory footprint.

Median end-to-end runtime:

- Sequential: 8.265210 seconds.
- OpenMP eight threads: 2.419316 seconds.
- Speedup: 3.4163x.
- Runtime reduction: 70.7289 percent.

![Memory usage](009_evidence/figures/05_memory_usage.png)

![End-to-end runtime](009_evidence/figures/06_end_to_end_runtime.png)

## 10. Reproduction

Configure a Release build with GDAL and OpenMP enabled.

    cmake -S . -B build/exp009d-openmp -DCMAKE_BUILD_TYPE=Release -DWILDFIRE_ENABLE_GDAL=ON -DWILDFIRE_ENABLE_OPENMP=ON -DBUILD_TESTING=ON

    cmake --build build/exp009d-openmp -j 4

    ctest --test-dir build/exp009d-openmp --output-on-failure

On macOS, the validated configuration explicitly selected
Homebrew LLVM and libomp. Explicit compiler and library
settings may be required if automatic detection fails.

Runtime selection:

    WILDFIRE_EXECUTION_MODE=openmp
    OMP_NUM_THREADS=8
    OMP_DYNAMIC=FALSE

The historical geographical CLI remains unchanged.

Formal benchmark reproduction:

    python scripts/benchmark_openmp.py

Run the benchmark in a fresh reproduction workspace.
Existing output directories are intentionally protected.

Evidence archival:

    python scripts/archive_openmp_evidence.py

The archival script expects all required geographical
validation outputs and benchmark results to exist.

## 11. Archived evidence

- [Benchmark summary](009_evidence/tables/009e_benchmark_summary.csv)
- [Individual measurements](009_evidence/tables/009e_individual_measurements.csv)
- [Warm-up measurements](009_evidence/tables/009e_warmups.csv)
- [009-C equivalence](009_evidence/tables/009c_geographical_equivalence.csv)
- [009-D equivalence](009_evidence/tables/009d_geographical_equivalence.csv)
- [009-F equivalence](009_evidence/tables/009f_geographical_equivalence.csv)
- [Benchmark environment](009_evidence/provenance/benchmark_environment.json)
- [Source checksums](009_evidence/provenance/source_checksums.json)
- [Evidence checksums](009_evidence/provenance/evidence_checksums.json)

The archive contains six performance figures in PNG and SVG
formats, CSV tables, raw logs and provenance records.

## 12. Limitations

Numerical equivalence does not establish real-world predictive
wildfire accuracy.

Only one geographical workload has formal repeated benchmarks.

Fine-timestep validation establishes execution equivalence,
not physical calibration or numerical convergence.

The benchmark was conducted in one session on battery power.

Benchmark repetitions check aggregate correctness without
exporting every raster.

Thread sanitizer verification and a general race-freedom
proof are not claimed.

Weak scaling, MPI propagation and PARAM deployment remain
outstanding.

Operational infrastructure risk and decision support remain
future work.

## 13. Conclusion

The OpenMP implementation achieved 4.1023x median
propagation speedup on the tested eight-thread Apple M1
configuration while preserving tested numerical outputs.

The implementation establishes the shared-memory reference
for subsequent MPI distributed-memory development.
