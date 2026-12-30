# HPC-Based Wildfire Spread Simulation and Early Warning System

A research prototype that combines geospatial and environmental data with a parallel wildfire-spread simulator to estimate modelled fire progression and conditional arrival times. Identification of exposed settlements, roads and critical assets is a project objective; operational asset-specific warning and exposure validation have not been demonstrated.

> **Status (30 December 2026):** Sequential, OpenMP, MPI and CUDA implemented, computationally validated and benchmarked for the tested historical workload; final repository checkpoint pending.
> **Study area (provisional lock):** Nainital district, Uttarakhand, India  
> **Project start:** 11 December 2026

## Objectives

- Build a reproducible wildfire-spread model in C++.
- Incorporate fuel/land-cover, terrain slope, and wind direction/speed.
- Compare a sequential baseline with OpenMP and MPI implementations.
- Evaluate CUDA only if usable GPU access is confirmed on the assigned HPC system.
- Estimate conditional fire-arrival windows and summarize potentially exposed assets.

## Repository layout

```text
wildfire-hpc-project/
├── configs/              # Model and experiment configuration
├── data/
│   ├── raw/               # Original downloads (not committed)
│   ├── processed/         # Clipped/reprojected model-ready data (not committed)
│   └── external/          # External reference data (not committed)
├── docs/                 # Scope, data, methodology, architecture
├── include/              # C++ headers
├── results/               # Figures, metrics and run logs
├── scripts/               # Data preparation and utility scripts
├── src/                   # C++ implementation
├── tests/                 # Unit and regression tests
├── build/                # Generated build outputs
├── CMakeLists.txt         # C++ build configuration
└── README.md
```

## Initial technology plan

- **Core:** C++17
- **Build and testing:** CMake 3.16+, CTest
- **Parallelism:** OpenMP, MPI; CUDA subject to GPU availability
- **Geospatial preprocessing:** GDAL/OGR, PROJ, QGIS and/or Python tooling
- **Data formats:** GeoTIFF, CSV, NetCDF, GeoPackage/GeoJSON
- **Version control:** Git

## First milestones

1. Confirm study boundary and obtain small representative data subsets.
2. Build a common projected grid and align all raster inputs.
3. Implement and test a sequential double-buffered spread model.
4. Add wind and terrain effects with explicit, documented assumptions.
5. Parallelize and benchmark; validate output and limitations.

## Building and running the simulation

### Prerequisites

- C++17-compatible GCC or Clang compiler.
- CMake 3.16 or newer.
- Make or another supported build tool.

Run these commands from the project root.

### Debug build

    cmake -S . -B build/debug -DCMAKE_BUILD_TYPE=Debug -DBUILD_TESTING=ON
    cmake --build build/debug --parallel 4
    ./build/debug/wildfire_sim
    (cd build/debug && ctest --output-on-failure)

### Release build

    cmake -S . -B build/release -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON
    cmake --build build/release --parallel 4
    ./build/release/wildfire_sim
    (cd build/release && ctest --output-on-failure)

### Build architecture

- wildfire_core: reusable static simulation library.
- wildfire_sim: standalone sequential executable.
- Six core CTest suites covering 43 correctness cases.
- Optional geographical suite containing 28 additional cases.

Runtime assertions remain enabled in Release tests.

Generated build artifacts are excluded from Git.

Both configurations have been validated on Apple Silicon
macOS using Apple Clang 21.0.0 and CMake 4.5.2.

PARAM compatibility remains unverified.

## Current simulation capabilities

- Deterministic four-neighbour propagation.
- Synchronous double-buffered state updates.
- Multiple initial ignition sources.
- Non-burnable and excluded cell handling.
- Persistent first ignition timestep records.
- Standalone arrival-time matrix and summary.
- Validated Debug and Release output equivalence.

Arrival values represent computational timesteps,
not physical fire-arrival estimates.

See [Arrival-Time Tracking](docs/ARRIVAL_TIME_TRACKING.md)
for implementation details and validation results.

## Geographical initialization

Optional geographical input support requires GDAL.

    cmake -S . -B build/geo-release -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON -DWILDFIRE_ENABLE_GDAL=ON

    cmake --build build/geo-release --parallel 4

    ./build/geo-release/wildfire_geo_init \
        data/processed/fuel/nainital_fuel_classes_aligned_utm44n.tif \
        data/processed/simulation/nainital_simulation_domain_mask.tif

    (cd build/geo-release && ctest --output-on-failure)

The full Nainital grid contains 9288592 cells.

Geographical initialization passed in Debug
and Release with zero observed state-buffer
or arrival-record mismatches.

GDAL remains disabled by default.

See [Geographical Integration](docs/GEOGRAPHICAL_INTEGRATION.md)
and [Experiment 002](docs/EXPERIMENT_002.md).

## Reproducibility and limitations

This is a decision-support **prototype**, not an operational warning service. Fire detections are satellite observations, not exact ignition times or complete fire perimeters. Spread estimates depend on simplified fuel, weather, terrain, and model assumptions. Every result must include its input-data period, spatial resolution, model parameters, and limitations.

See [`docs/`](docs/) for project scope, data sources, methodology, and architecture.

## OpenMP environmental wildfire simulation

The geographical environmental propagation model now supports
optional OpenMP shared-memory execution.

Formal Nainital benchmarking achieved 4.1023x median
propagation speedup using eight threads while preserving
tested numerical geographical outputs.

Enable OpenMP through WILDFIRE_ENABLE_OPENMP=ON.

Set WILDFIRE_EXECUTION_MODE=openmp and OMP_NUM_THREADS=8
when executing the geographical simulator.

Sequential execution remains the default.

See the [OpenMP experiment report](docs/experiments/009_openmp_environmental_simulation.md)
for implementation, measurements and limitations.

The physical model remains experimental and is not an
operationally validated wildfire forecasting system.

## MPI distributed-memory environmental wildfire simulation

Experiment 010 implements distributed-memory execution using MPI.

Implemented capabilities:

- Balanced contiguous row-wise domain decomposition.
- Static fuel and elevation halo exchange.
- Dynamic fire-state halo exchange.
- Wind-dependent diagonal propagation across rank boundaries.
- Synchronous state updates and persistent arrival records.
- Historical weather sampling using global geographical indices.
- Portable geographical binary initialization.
- Distributed MPI-IO output.
- Reconstruction of four geographical GeoTIFF products.

### MPI build

    cmake -S . -B build/mpi-release -DCMAKE_BUILD_TYPE=Release -DWILDFIRE_ENABLE_MPI=ON -DBUILD_TESTING=ON
    cmake --build build/mpi-release
    ctest --test-dir build/mpi-release --output-on-failure

Enable WILDFIRE_ENABLE_GDAL when geographical raster initialization
and portable grid export are required.

MPI execution with prepared portable inputs does not require GDAL.

### MPI geographical execution

    mpirun -np 4 ./build/mpi-release/wildfire_mpi_environmental_sim grid.bin weather.bin 1714122000 1800 30 result

The optional output prefix generates result_state.bin and
result_arrival.bin.

### Experiment 010 results

| Metric | Result |
|---|---:|
| Historical geographical cells | 9,288,592 |
| Repeated geographical comparisons | 966,013,568 |
| Geographical mismatches | 0 |
| Reconstructed GeoTIFFs | 52 |
| Combined CPU regression tests | 25/25 |
| Formal PARAM benchmark executions | 60/60 |
| Best MPI strong scaling speedup | 2.9103x |
| Best four-rank parallel efficiency | 72.76% |
| Four-rank two-node weak scaling efficiency | 94.44% |
| Propagation runtime reduction | 65.64% |

Sequential, OpenMP and MPI remain separate validated
execution implementations.

Combined build support does not imply hybrid MPI/OpenMP execution.

See [Experiment 010](docs/experiments/010_mpi_environmental_simulation.md),
[Benchmarks](docs/BENCHMARKS.md),
[Validation](docs/VALIDATION.md), and
[Mathematical Foundations](docs/MATHEMATICAL_FOUNDATIONS.md).

Earlier development status entries describe historical checkpoints.

At the Experiment 010 checkpoint, the next computational phase was CUDA acceleration (completed in Experiment 011 below).

Physical wildfire spread calibration and operational early-warning
validation remain outstanding.

## Single-command local project demonstration

From the project directory, activate the existing Python
environment and execute:

    python3 scripts/run_project.py

The runner builds the combined CPU backends, executes the
regression suite, verifies geographical outputs and generates
local sequential, OpenMP, MPI and synthetic weak scaling
benchmark measurements.

For compilation and regression testing only:

    python3 scripts/run_project.py --build-only

For a shorter performance demonstration:

    python3 scripts/run_project.py --repeats 1

For five measured repetitions per configuration:

    python3 scripts/run_project.py --repeats 5

The runner requires the prepared geographical and historical
weather inputs, the MacBook toolchain and the project's Python
dependencies.

Generated demonstration results are stored under build/demo-runs
and do not overwrite the formal experimental evidence.

Local demonstrations are not replacements for formal multi-node
PARAM experiments. The PARAM benchmark scripts and recorded
measurements remain in the Experiment 010 evidence directory.

## CPU runner closure - 2026-12-30

The universal CPU runner now includes permanent Python
orchestration regression tests.

The combined Release configuration passed all 26 CTest
entries, including the new suite of 12 Python tests.

The uninterrupted local demonstration completed:

- Sequential, OpenMP and MPI historical execution.
- MPI GeoTIFF reconstruction.
- 74,308,736 raster-value comparisons with zero mismatches.
- Historical reached-cell count: 26,880.
- Ten benchmark configurations and twenty executions.
- Automatic CSV and benchmark figure generation.

Run the permanent orchestration tests independently:

    python3 tests/test_project_runner.py

Run the complete local demonstration:

    python3 scripts/run_project.py --repeats 1

At this CPU checkpoint, the CUDA backend was not yet integrated; Experiment 011 below completes it.

See docs/experiments/010_runner_evidence for preserved
demonstration evidence and SHA-256 checksums.

## CUDA implementation and four-backend workflow

Experiment 011 extends sequential, OpenMP and MPI with CUDA while preserving
the synchronous environmental model, directional progress and arrival times.
The historical grid contains 9288592 cells (2456 x 3782); 157 initial burning
cells reach 26880 after 60 updates of 30 seconds (1800 simulated seconds).

Synthetic CUDA tests: 4200360 comparisons. Historical CPU-CUDA equivalence:
55731552 comparisons, zero mismatches. Combined geographical audit:
111463104 comparisons, zero mismatches.

| Median metric | Sequential (s) | CUDA (s) | Speedup |
|---|---:|---:|---:|
| Propagation | 12.267342 | 0.061908 | 198.15x |
| Simulation loop | 12.267555 | 0.061996 | 197.88x |
| Application | 13.620 | 1.590 | 8.57x |

Five measured repetitions per backend on PARAM rdgpu01 (Xeon Gold 6240R,
A100 80GB PCIe), excluding one warmup per backend.

```bash
python scripts/run_project.py
python scripts/run_project.py --build-only
python scripts/run_project.py cuda-evidence --help
python3 scripts/run_project.py cuda-live --help
```

Imported evidence is not live CUDA execution. See
[CUDA deployment](docs/CUDA_DEPLOYMENT.md) and
[Experiment 011](docs/experiments/011_cuda_environmental_simulation.md).
The physical model remains experimental, not an operationally calibrated
forecast or emergency decision system.

For the mathematical reference covering all four backends, see [Mathematical Foundations](docs/MATHEMATICAL_FOUNDATIONS.md). For the source-only review and remaining limitations, see [Final Source Audit](docs/FINAL_SOURCE_AUDIT.md).
