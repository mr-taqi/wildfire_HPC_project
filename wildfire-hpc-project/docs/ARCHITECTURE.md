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
