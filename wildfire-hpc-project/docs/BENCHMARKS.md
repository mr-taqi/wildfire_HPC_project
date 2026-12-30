# Wildfire HPC — Performance and benchmarking

## Measurement status

Experiment 008 has single-run development performance observations, not formal repeated comparative benchmarks. Different validators perform different workloads; comparing their times is not parallel speedup.

The central sources are the [Experiment 008 report](experiments/008_geographical_environmental_simulation.md), [original performance CSV](experiments/008_evidence/tables/development_performance.csv), [detailed phase timings](benchmarks/experiment_008_phase_timings.csv) and [environment record](experiments/008_evidence/provenance/environment.json).

## Platform

Apple M1, 8 physical/logical CPUs, 8 GiB RAM, ARM64, sequential C++ Release. GDAL 3.13.3; observed Python packages: NumPy 2.5.5, Rasterio 1.5.2, Matplotlib 3.11.2. Exact compiler, CMake and OS are recorded in environment.json, captured after the experiments. No OpenMP, MPI or GPU results are claimed.

## Historical context

Experiment 003 reported Debug propagation 4.1936 s and Release 0.738473 s (different build configurations of the historical baseline). Experiment 004 separated geographical output from propagation timing. Experiment 005 established compact weather storage and numerical agreement. Experiments 006–007 introduced environmental spread and physical accumulation. Their original reports remain authoritative; these are not directly comparable workloads to Experiment 008.

## Experiment 008 observed runtime

| Workload | Wall seconds | Propagation seconds |
|---|---:|---:|
| Full-grid DEM validation | 0.88 | — |
| Full environmental initialization and runner validation | 1.23 | — |
| Full-domain weather validation | 6.63 | — |
| Single physical update | 1.32 | 0.140048 |
| 30-minute simulation, no export | 8.82 | 7.944268 |
| 30-minute simulation, dt30, export | 9.66 | 7.948324 |
| 30-minute simulation, dt15, export | 17.62 | 15.968093 |
| 30-minute simulation, dt10, export | 25.35 | 24.098947 |

### Instrumented phases

| Phase | Seconds |
|---|---:|
| Full environmental raster loading | 0.130283 |
| Environmental initialization | 0.113055 |
| Full-grid property validation | 0.086538 |
| Runner construction | 0.096590 |
| Weather reference load and validation | 0.107587 |
| Full-domain weather loading | 0.065403209 |
| Full-domain mapping validation | 0.010307667 |
| Full-domain weather sampling and checks | 5.745520417 |

| Historical run phase | dt30 no export | dt30 with export |
|---|---:|---:|
| Setup | 0.483606 | 0.412010 |
| Snapshot preparation | 0.000134 | 0.000104 |
| Propagation | 7.944268 | 7.948324 |
| Complete simulation loop | 7.944728 | 7.948825 |
| Final audit | 0.042472 | 0.042500 |
| Geographical output | — | 0.686465 |

Smoke-test setup 0.494037 s, snapshot 0.000004 s, audit 0.042401 s were previously transcribed; retain as preliminary reported values. Exact dt15 and dt10 setup and loop details are retained in the original [dt15 log](experiments/008_evidence/logs/dt15.log) and [dt10 log](experiments/008_evidence/logs/dt10.log); use those logs as primary evidence.

### Memory

| Workload | Maximum RSS bytes | Peak footprint bytes |
|---|---:|---:|
| Full-grid DEM | 103514112 | 71893664 |
| Environmental initialization | 891437056 | 871302368 |
| Full-domain weather | 165937152 | 134316752 |
| dt30 without export | 987004928 | 971818328 |
| dt30 with export | 1031487488 | 1282688536 |
| dt15 with export | 990183424 | 1283360280 |
| dt10 with export | 811810816 | 1282737688 |

Maximum RSS and macOS peak footprint are distinct. The earlier archived smoke-test memory values (985366528 and 971900248 bytes) are transcriptions that have not been cross-checked against the original raw terminal record at this checkpoint. Do not use them as independently verified measurements. Do not infer lower memory complexity from the variable RSS across the three runs.

Environmental vector payload 148617472 bytes; incoming-edge progress payload 594469888 bytes; two state buffers plus Int32 arrivals 55731552 bytes. Core payload totals 798818912 bytes before other allocations. Four output rasters have total numerical payload 130040288 bytes. Exact compressed sizes and ratios are recorded in [raster storage](benchmarks/experiment_008_raster_storage.csv).

### Resolution and computational cost

| dt (s) | Updates | Propagation (s) | Mean ms/update | Relative cost (vs dt30) |
|---:|---:|---:|---:|---:|
| 30 | 60 | 7.948324 | 132.472 | 1.000 |
| 15 | 120 | 15.968093 | 133.067 | 2.009 |
| 10 | 180 | 24.098947 | 133.883 | 3.032 |

![Observed computational cost](experiments/008_evidence/figures/02_computational_cost.png)

For fixed grid and bounded neighbour count, the full-grid propagation work scales with update count. Weather lookups may introduce additional logarithmic mapping lookup cost for candidates. The measured per-update cost is approximately stable here; no general scaling law has been experimentally established for varying grid size.

The no-export run's physical-time/propagation-time ratio is 1800 / 7.944268 ≈ 226.58. Its end-to-end ratio is 1800 / 8.82 ≈ 204.08. These are simulation-to-computation ratios, not parallel speedups.

Full-domain weather sample throughput: 291334292 / 5.745520417 ≈ 50.71 million samples/s, including the checking workload. The weather validator does not execute the propagation engine.

## Proposed formal benchmark protocol

Freeze a sequential reference commit. Before changing numerical behaviour, preserve identical input files, parameters, physical duration, timestep, state arrays and arrival arrays. Record compiler flags, platform, CPU allocation, thread/process placement, scheduling, memory metrics and timing boundaries. Compare sequential and parallel implementations on the same hardware whenever possible.

Begin with warm-up runs followed by ten measured repetitions per configuration. Retain individual observations; summarize median, mean, sample standard deviation, minimum and maximum. Increase repetition count if variability warrants it. Record any interference or thermal/power differences where practicable.

Time setup, snapshots, propagation, entire loop, validation, export and end-to-end separately. Disable output for computational timing; run separate correctness/export checks. Verify full numerical output equivalence for each configuration before treating its timing as a benchmark result.

## Planned OpenMP, MPI and PARAM experiments

OpenMP: thread count, schedule, affinity, runtime distribution, output equivalence, memory, speedup, efficiency. MPI: implementation/version, rank/node layout, domain partition, halo exchange, communication/computation timings, correctness, strong and weak scaling. PARAM: document actual allocation and compiler; compare against a sequential baseline on the same platform. MacBook-to-PARAM comparisons are cross-platform ratios, not isolated parallel speedup.

Strong scaling fixes problem size. Weak scaling approximately fixes work per processing element. Parallel speedup S_p = T_1/T_p and efficiency E_p = 100 S_p/p percent. See [Mathematical Foundations](MATHEMATICAL_FOUNDATIONS.md) Sections 28–31 and 52–54 for formulas and examples. No measured parallel speedup or formal scaling results yet.

## Experiment 009 - Formal OpenMP results

| Configuration | Median (s) | Mean (s) | SD (s) | CV (%) | Speedup | Efficiency (%) |
|---|---:|---:|---:|---:|---:|---:|
| sequential | 7.745488 | 7.754307 | 0.016378 | 0.211 | 1.0000 | 100.00 |
| openmp_t1 | 7.716354 | 7.725478 | 0.021809 | 0.282 | 1.0038 | 100.38 |
| openmp_t2 | 4.397557 | 4.409551 | 0.029958 | 0.679 | 1.7613 | 88.07 |
| openmp_t4 | 2.779516 | 2.780918 | 0.006801 | 0.245 | 2.7866 | 69.67 |
| openmp_t8 | 1.888080 | 1.906216 | 0.033022 | 1.732 | 4.1023 | 51.28 |

Fifty measured executions and five excluded warm-ups.

Fixed geographical workload, 30-second timestep,
60 updates and geographical export disabled.

Eight-thread propagation speedup: 4.1023x.
End-to-end speedup: 3.4163x.

Benchmarks were conducted on battery power in one session.

See [Experiment 009](experiments/009_openmp_environmental_simulation.md)
for the current results and archived evidence.

## Experiment 010 - Formal MPI results

Platform: PARAM Rudra, Intel Xeon Gold 6240R, GCC 12.3,
Open MPI 4.1.5 and core-bound MPI processes.

Transport: OB1 with self, vader and TCP.

The training QoS restricts formal experiments to four CPUs
and two nodes.

### Strong scaling

| Nodes | Ranks | Median seconds | Speedup | Efficiency (%) |
|---:|---:|---:|---:|---:|
| 1 | 1 | 13.574181 | 1.0000 | 100.00 |
| 1 | 2 | 7.716304 | 1.7592 | 87.96 |
| 1 | 4 | 4.841838 | 2.8035 | 70.09 |
| 2 | 2 | 7.495664 | 1.8109 | 90.55 |
| 2 | 4 | 4.664159 | 2.9103 | 72.76 |

Fixed workload: 9,288,592 cells and 60 updates.

Geographical export was disabled during timing.

The baseline is one MPI rank, not the native sequential executable.

### Weak scaling

| Nodes | Ranks | Global cells | Median seconds | Efficiency (%) |
|---:|---:|---:|---:|---:|
| 1 | 1 | 524288 | 1.364507 | 100.00 |
| 1 | 2 | 1048576 | 1.414430 | 96.47 |
| 1 | 4 | 2097152 | 1.465191 | 93.13 |
| 2 | 2 | 1048576 | 1.381070 | 98.80 |
| 2 | 4 | 2097152 | 1.444784 | 94.44 |

Each rank owns 524,288 cells and reaches 252 cells.

The synthetic workload uses repeated isolated environmental
tiles and constant synthetic weather.

The campaign comprises 50 measured runs and 10 warm-ups.
All 60 executions passed numerical accounting.

All ten configurations have coefficients of variation below
0.6 percent.

The maximum rank peak RSS decreased from 961.09 MiB to
324.64 MiB in the two-node four-rank strong scaling configuration.

The sum of rank peak RSS values increased to 1298.01 MiB.

The sum of rank peaks is not necessarily simultaneous
application-wide peak memory.

Two-node results show a modest placement-related runtime
advantage but do not isolate network communication overhead.

OpenMP and MPI results use different hardware and different
reference implementations. Their speedups must not be treated
as a controlled direct backend comparison.

See [Experiment 010](experiments/010_mpi_environmental_simulation.md)
and its statistical evidence.

## Experiment 011: formal sequential versus CUDA benchmark

Job 196884, PARAM rdgpu01, Xeon Gold 6240R (2.40 GHz nominal), A100 80GB PCIe,
GCC 12.3.0, CUDA 12.3, sm_80, O3. Same node, 9288592 cells, 60 updates,
one warmup and five measured runs per backend, alternating order.
All twelve executions matched reference state and arrival hashes.

| Metric | Sequential median (s) | CUDA median (s) | Speedup |
|---|---:|---:|---:|
| Propagation | 12.267342 | 0.061908 | 198.154390 |
| Simulation loop | 12.267555 | 0.061996 | 197.876557 |
| Application wall time | 13.620 | 1.590 | 8.566038 |

Propagation reduction: 99.495343%; application reduction: 88.325991%.
Propagation includes associated host operations, not isolated kernel timing.
Application includes setup, propagation, audit and output. No explicit
exclusive allocation or fixed CPU affinity was enforced. Earlier OpenMP and
MPI results retain their own experimental context.

See `experiments/011_cuda_evidence/benchmark/` and
`scripts/analyze_cuda_benchmarks.py` for reproducible statistics and figures.

![CUDA propagation runtime](experiments/011_cuda_evidence/benchmark/analysis/cuda_propagation_runtime.png)

![CUDA application runtime](experiments/011_cuda_evidence/benchmark/analysis/cuda_application_runtime.png)
