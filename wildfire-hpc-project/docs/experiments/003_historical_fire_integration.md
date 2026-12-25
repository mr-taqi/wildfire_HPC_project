# Experiment 003 - Historical Fire Integration

## Date

25 December 2026

## Objective

Integrate historical NASA FIRMS active-fire observations
into the geographical C++ wildfire simulation and verify
multi-source deterministic propagation independently.

## Historical dataset

- Provider: NASA FIRMS.
- Products: VIIRS NOAA-20, NOAA-21 and S-NPP.
- Collection: 2.
- Acquisition period: 20 April to 5 May 2024.
- Requested bounds: 78.80,28.90,80.05,29.70.
- Coordinate order: longitude, latitude.
- Total observations: 10803.
- Invalid observations detected: 0.
- Repeated observation keys: 0.

### Observation filtering

| Category | Observations |
|---|---:|
| Raw observations | 10803 |
| Low confidence | 1145 |
| Outside simulation grid | 2355 |
| Excluded simulation domain | 2354 |
| Domain candidates | 4949 |
| Non-burnable candidates | 12 |
| Burnable candidates across all dates | 4937 |
| Eligible before initialization window | 1991 |
| Selected initialization observations | 157 |
| Eligible at or after initialization cutoff | 2789 |
| Unique initial burning cells | 157 |

Filtering rejection categories are mutually exclusive.

## Initialization configuration

- Study area: Nainital district, Uttarakhand.
- Initialization window: 26 April 2024, 07:00-09:00 UTC.
- Window start inclusive and end exclusive.
- Simulation reference time: 09:00 UTC.
- Accepted confidence categories: nominal and high.
- Accepted thermal anomaly type: presumed vegetation fire.
- Burnable fuel classes: 1,2,3,4,5,8,9,10.
- Coordinate transformation: EPSG:4326 to EPSG:32644.
- Raster mapping: inverse affine transformation.
- Initialization method: representative centroid cell.
- Initial arrival timestep: 0.
- Initial ignition cells: 157.
- Duplicate selected cells: 0.
- Physical timestep duration: uncalibrated.

### Selected satellite observations

| Satellite | Observations |
|---|---:|
| NOAA-20 | 62 |
| NOAA-21 | 50 |
| S-NPP | 45 |

### Selected fuel classes

| Fuel | Observations |
|---|---:|
| Forest | 143 |
| Grass | 10 |
| Cropland | 3 |
| Sparse vegetation | 1 |

## Implementation

- scripts/map_firms_observations.py
- scripts/select_firms_ignitions.py
- include/HistoricalIgnition.hpp
- src/HistoricalIgnition.cpp
- src/historical_sim_main.cpp
- tests/test_historical_ignition.cpp

The historical ignition loader validates the complete
input before modifying the fire state.

Both state buffers and persistent arrival records
are initialized consistently.

The original propagation engine remains unchanged.

## Simulation model

- Sequential C++17.
- Deterministic four-neighbour propagation.
- Synchronous double-buffer updates.
- Persistent burning baseline.
- Excluded and non-burnable barriers preserved.
- Independent multi-source BFS correctness reference.

Burning cells remain Burning after ignition.
Automatic transition to Burned is not implemented.

## Simulation results

| State | Step 0 | Step 10 |
|---|---:|---:|
| Unburned | 4702969 | 4676926 |
| Burning | 157 | 26200 |
| Burned | 0 | 0 |
| NonBurnable | 72846 | 72846 |
| Excluded | 4512620 | 4512620 |
| Total | 9288592 | 9288592 |

Newly reached cells: 26043.

Theoretical unobstructed upper bound: 34697 cells.

Actual reached cells: 26200.

Debug and Release results agreed with the
independent BFS reference.

## Correctness results

| Configuration | Result |
|---|---|
| Core Debug | 7/7 |
| Core Release | 7/7 |
| Geographical Debug | 8/8 |
| Geographical Release | 8/8 |

Additional checks:

- Raster coordinate mapping: 10/10.
- Coordinate round-trip: PASS.
- Python ignition selection: 21/21.
- C++ historical ignition checks: 28/28.
- Historical input checksums: 3/3.
- Original geographical regression: PASS.
- Historical zero-step validation: PASS.
- Historical ten-step Debug validation: PASS.
- Historical ten-step Release validation: PASS.

Full-grid comparisons:

- Original geographical regression: 27865776.
- Historical zero-step validation: 46442960.
- Historical Debug execution: 46442960.
- Historical Release execution: 46442960.
- Combined comparisons: 167194656.
- Observed mismatches: 0.

## Preliminary sequential performance

| Build | Propagation runtime (seconds) |
|---|---:|
| Debug | 4.1936 |
| Release | 0.738473 |

Timing covers propagation only.

Release acceleration relative to Debug is approximately
5.68 times. This is compiler optimization acceleration,
not OpenMP or MPI parallel speedup.

These are individual measurements, not repeated
statistical benchmarks.

## Debugging record

The first historical ignition test incorrectly assumed
that burning cells transition to Burned after one step.

Inspection of the existing SpreadModel implementation
confirmed persistent burning.

The new historical test and BFS state interpretation
were corrected. The original simulation physics and
arrival-time implementation were not modified.

All subsequent regression tests passed.

## Scientific limitations

- District-wide multi-source engineering baseline.
- Not a reconstruction of a single confirmed wildfire.
- FIRMS detections are not exact original ignition points.
- Satellite footprints are larger than simulation cells.
- Fuel classification represents ESA WorldCover 2021.
- Weather, terrain-dependent rates and fuel consumption
  are not yet integrated into propagation.
- Physical arrival times are not calibrated.
- Reached cells do not establish actual burned area.
- Later observations remain separate from initialization
  and require event-specific validation.
- No operational wildfire warning claim is made.

## Conclusion

Historical fire initialization and geographical
propagation have been successfully integrated.

The sequential model is now a verified engineering
reference for georeferenced output, environmental
spread modelling and future HPC parallelization.

## Processed input checksums

- input_sha256: `f24f1dc227a5aebe6b84dd9a12414171e64ee0602bd0e707bada2bd4275c7df7`
- ignitions_sha256: `8ace96c07ed7111a7da0a85247468eac72569e306af3a4ea98c3515afb17c13b`
- provenance_sha256: `2d0b9e332cc34cc6f712f803f403a64c57acc841c15bb919bd905db1cd315e87`
