# Initial Software Architecture

```text
Geospatial inputs
  ├── FIRMS active-fire observations
  ├── WorldCover land-cover raster
  ├── SRTM elevation -> slope/aspect
  ├── ERA5 wind/weather time series
  └── OSM assets + administrative AOI
           |
           v
Data preparation (scripts/)
  ├── validation, clipping, reprojection
  ├── raster alignment / resampling
  └── model-grid and metadata export
           |
           v
C++ model core (include/, src/)
  ├── grid + cell state
  ├── spread rules (fuel, wind, terrain)
  ├── sequential reference implementation
  ├── OpenMP implementation
  └── MPI domain decomposition (+ halos)
           |
           v
Outputs (results/)
  ├── burned-area / arrival-time grids
  ├── exposed-asset summaries
  ├── correctness and performance metrics
  └── maps and experiment logs
```

## Proposed modules

- `Grid`: dimensions, georeferencing, cell values, and nodata handling.
- `Environment`: fuel proxy, elevation-derived terrain factors, and time-varying wind.
- `FireState`: current/next state buffers, persistent arrival records, and timestep bookkeeping.
- `SpreadModel`: deterministic transition rules and later probabilistic extension.
- `SequentialRunner`: reference execution.
- `OpenMPRunner`: shared-memory parallel execution.
- `MPIRunner`: distributed domain decomposition and halo exchange.
- `Metrics`: runtime, speedup, efficiency, and correctness comparisons.
- `OutputWriter`: machine-readable results and geospatial outputs.


## Implemented arrival-time architecture

Validated on 2026-12-24.

FireState owns:

- Two one-byte-per-cell state buffers.
- One four-byte-per-cell arrival array.
- Current buffer index and timestep counter.

Arrival records are committed after next-state
calculations and before switching buffer roles.

The arrival array is persistent and is not
double-buffered.

The complete advance operation is O(N).
Buffer role switching remains O(1).

The standalone executable displays the final
arrival matrix and category counts.

See [Arrival-Time Tracking](ARRIVAL_TIME_TRACKING.md).

Geospatial outputs, environmental spread rules,
OpenMP and MPI remain future development work.

## Implemented geographical input architecture

Validated on 2026-12-24.

The optional wildfire_geo library contains
GeoRaster and GeoInitialization components.

GeoRaster performs GDAL raster loading
and geographical alignment validation.

GeoInitialization converts fuel and domain
values into FireState initialization.

wildfire_geo depends on wildfire_core.

wildfire_core remains independent of GDAL.

The wildfire_geo_init executable validates
full geographical initialization.

The existing wildfire_sim executable remains
the synthetic reference implementation.

See [Geographical Integration](GEOGRAPHICAL_INTEGRATION.md).

## Historical fire initialization - Experiment 003

NASA FIRMS archives
    -> Python observation mapping
    -> confidence, domain and fuel filtering
    -> historical initialization window
    -> unique row/column ignition CSV
    -> C++ HistoricalIgnition module
    -> geographical FireState initialization
    -> existing SequentialRunner
    -> persistent arrival-time records

The historical ignition module belongs to wildfire_core
and does not require GDAL.

The geographical executable wildfire_historical_sim
combines GDAL-based raster input with the core
historical ignition and sequential simulation modules.

Independent multi-source BFS validates first arrival
timesteps and persistent-burning cell states.

The existing SpreadModel physics remains unchanged.

## Geographical output - Experiment 004

Validated FireState
    -> reusable GeoOutput module
    -> GDAL GeoTIFF export
    -> exact metadata and pixel read-back verification
    -> Python geographical visualization

The exporter belongs to wildfire_geo and preserves
the GDAL-independent wildfire_core library.

The historical simulation executable accepts an
optional output directory.

Three output rasters are generated:

- fire_state.tif
- arrival_time.tif
- initial_ignitions.tif

Raster output is excluded from propagation timing.

The visualization script reconstructs cumulative
fire progression from persistent arrival records.

## Historical weather integration - Experiment 005

ERA5 NetCDF
    -> Python validation and preprocessing
    -> native hourly weather arrays
    -> precomputed geographical mapping
    -> portable versioned weather binary
    -> C++ WeatherData
    -> immutable weather snapshot during evaluation
    -> local cell weather

WeatherData belongs to wildfire_core and requires
no GDAL dependency.

Temporal interpolation is performed before spatial
interpolation.

The original weather components are interpolated
before calculating nonlinear derived quantities.

The existing deterministic SpreadModel is unchanged.

## Environmental propagation - Experiments 006 and 007

The computational core now contains separate modules:

- WeatherData: historical local environmental weather.
- EnvironmentalSpread: directional rate and eligibility.
- EnvironmentalRunner: physical edge progress and
  synchronous ignition updates.
- FireState: persistent first-arrival timestep tracking.

The original deterministic SpreadModel remains unchanged.

The environmental runner uses target-centred traversal.
Each target owns eight incoming-edge progress values.

See [Mathematical Foundations](MATHEMATICAL_FOUNDATIONS.md)
for equations, numerical examples and implementation details.

## Current geographical environmental architecture — Experiment 008 (27 December 2026)

This section supersedes earlier historical future-work descriptions.

```text
WorldCover fuel + domain mask + SRTM Int16 DEM
                    |
             GeoRaster / GeoInitialization (wildfire_geo)
                    |
             FireState + EnvironmentalCell vector + pixel dimensions
                    |
FIRMS ignition CSV -> historical environmental driver <- ERA5 WeatherData
                    |
             EnvironmentalSpread / EnvironmentalRunner (wildfire_core)
                    |
             Synchronous updates + persistent first arrival + edge progress
                    |
             Optional GeoOutput (wildfire_geo)
                    |
             State / arrival steps / physical seconds / initial seeds
                    |
             Python visualization + numerical sensitivity analysis
```

`wildfire_core` remains GDAL-independent. `wildfire_geo` owns raster reading, geographical initialization and output. `wildfire_environmental_sim` coordinates historical ignitions, immutable interval-beginning weather snapshots and the existing physical runner. Each target owns eight independent incoming-edge progress slots. Move semantics transfer the environment vector without a deep copy. The original deterministic engine and legacy output mode remain available.

Optional output is timed separately from propagation. Scientific figures and compact evidence are archived under `docs/experiments/008_evidence/`; raw regenerated rasters remain outside tracked documentation. OpenMP and MPI are pending.

See [Experiment 008](experiments/008_geographical_environmental_simulation.md), [Benchmarks](BENCHMARKS.md), [Validation](VALIDATION.md) and [Mathematical Foundations](MATHEMATICAL_FOUNDATIONS.md).

## Experiment 009 - Shared-memory architecture

Optional OpenMP execution parallelizes row candidate discovery,
directional candidate computations, next-buffer preparation
and arrival-time recording.

Weather sampling, deterministic candidate merging, staged
commits and final buffer swaps remain sequential.

Row-local storage and target-local progress ownership avoid
competing writes. Integer reduction combines ignition counts.

Sequential execution remains the default.

See [Experiment 009](experiments/009_openmp_environmental_simulation.md).

## Experiment 010 - Distributed-memory architecture

    Geographical inputs and historical ignitions
                         |
              Portable grid exporter
                         |
             WFGRID01 + weather binary
                         |
                Row decomposition
                         |
          +--------------+--------------+
          |              |              |
       Rank 0   <-->   Rank 1   <-->   Rank P-1
          |              |              |
           Local environmental propagation
           Local current and next state buffers
           Local arrival and directional progress
                         |
             Collective validation and counts
                         |
                 Distributed MPI-IO
                         |
              Raw geographical arrays
                         |
                GeoTIFF reconstruction

The wildfire_mpi library extends the existing GDAL-independent
computational core.

DomainDecomposition determines balanced contiguous row ownership.

HaloExchange transfers upper and lower boundary rows using
blocking MPI_Sendrecv operations.

MPIEnvironmentalRunner preserves synchronous updates and reuses
the existing EnvironmentalSpread model.

Static fuel and elevation halos are initialized once.
Dynamic fire-state halos are exchanged every timestep.

Historical weather data remains replicated across ranks.
Global cell indices ensure consistent weather sampling.

Collective MPI-IO writes disjoint output segments without
gathering the complete grid on rank zero.

The combined Sequential/OpenMP/MPI/GDAL configuration passed
25/25 regression tests.

This section supersedes earlier architecture status statements
describing OpenMP or MPI as pending.

CUDA will be developed as an independent optional backend.

## Experiment 011: CUDA architecture extension

The four backends share the environmental propagation and output contract.

```text
Historical grid + weather binary
  |-- Sequential
  |-- OpenMP
  |-- MPI
  `-- CUDA
       |-- GPU candidate discovery
       |-- Host weather sampling
       |-- GPU directional evaluation
       `-- Synchronous state commit
  -> State and arrival outputs
  -> Geographical reconstruction, equivalence and performance analysis
```

CUDA uses target-owned work, independent directional progress and read-only
current state per update. Existing host weather sampling is reused.
Relevant files: `include/CUDAEnvironmentalRunner.hpp`,
`src/CUDAEnvironmentalRunner.cu`, `src/cuda_environmental_sim_main.cpp`,
`src/portable_sequential_sim_main.cpp`, `scripts/run_cuda_workflow.py`.

CUDA is optional. The direct PARAM path compiles on login02 and runs via
Slurm on rdgpu01. The runner distinguishes imported evidence from live GPU
execution. See [CUDA deployment](CUDA_DEPLOYMENT.md).
