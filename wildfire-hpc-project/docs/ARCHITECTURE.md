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
- `FireState`: current/next state buffers and timestep bookkeeping.
- `SpreadModel`: deterministic transition rules and later probabilistic extension.
- `SequentialRunner`: reference execution.
- `OpenMPRunner`: shared-memory parallel execution.
- `MPIRunner`: distributed domain decomposition and halo exchange.
- `Metrics`: runtime, speedup, efficiency, and correctness comparisons.
- `OutputWriter`: machine-readable results and geospatial outputs.
