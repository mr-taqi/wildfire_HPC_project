# Experiment 004 - Geographical Output and Visualization

## Date

26 December 2026

## Objective

Export the validated historical geographical simulation
into georeferenced raster datasets and generate
reproducible scientific visualizations.

## Starting checkpoint

158eb0b7cc07925fdf18e7d0f8e474a0edbf2b63

Experiment 003 established historical FIRMS ignition
integration and independently verified sequential
propagation.

## Implementation

- include/GeoOutput.hpp
- src/GeoOutput.cpp
- tests/test_geo_output.cpp
- scripts/visualize_simulation.py
- Optional output directory in wildfire_historical_sim.
- GDAL-dependent CMake output integration.

The original simulation engine remains unchanged.

Output generation and validation are performed outside
the propagation timing interval.

## Geographical output contract

- Grid rows: 2456.
- Grid columns: 3782.
- Total cells: 9288592.
- CRS: EPSG:32644.
- Pixel area: 831.8762352909858 square metres.
- Lossless LZW compression.
- Tiled single-band GeoTIFF.
- Exact reference affine transformation.
- No assigned NoData value.

Explicit simulation states and arrival-time sentinel
values are preserved.

### Fire state

| Value | Meaning |
|---:|---|
| 0 | Unburned |
| 1 | Burning |
| 2 | Burned |
| 3 | NonBurnable |
| 4 | Excluded |

### Arrival time

| Value | Meaning |
|---:|---|
| -4 | Unknown arrival |
| -3 | Unreached |
| -2 | Non-burnable |
| -1 | Excluded |
| 0 | Initial ignition |
| Positive | First arrival timestep |

Physical timestep duration remains uncalibrated.

### Initial ignition raster

- 0: Other cell.
- 1: Initial ignition cell.

The ignition mask contains exactly 157 cells.

## Simulation results

- Historical initialization: 26 April 2024.
- Observation window: 07:00-09:00 UTC.
- Initial burning cells: 157.
- Final timestep: 10.
- Final reached cells: 26200.
- Newly reached cells: 26043.
- Modelled reached-cell area: 21.79515736462383 km2.
- Final burned cells: 0.
- Propagation runtime: 0.745282 seconds.
- Execution mode: Sequential Release.

The runtime is a single preliminary measurement,
not a formal HPC benchmark.

## Correctness validation

| Build configuration | CTest result |
|---|---|
| Core Debug | 7/7 |
| Core Release | 7/7 |
| Geographical Debug | 9/9 |
| Geographical Release | 9/9 |

Total CTest suite executions: 32/32.

Additional results:

- Controlled geographical output checks: 11/11.
- Independent Python output checks: 41/41.
- Independent BFS reference: PASS.
- Historical source checksum: PASS.
- Full GeoTIFF read-back comparisons: 27865776.
- GeoTIFF pixel mismatches: 0.
- Exact geotransform and semantic CRS: PASS.
- All historical ignition coordinates preserved: PASS.
- Original simulation engine unchanged: PASS.

## Propagation statistics

| Timestep | New cells | Cumulative cells | Modelled area (km2) |
|---:|---:|---:|---:|
| 0 | 157 | 157 | 0.130605 |
| 1 | 625 | 782 | 0.650527 |
| 2 | 1228 | 2010 | 1.672071 |
| 3 | 1756 | 3766 | 3.132846 |
| 4 | 2217 | 5983 | 4.977116 |
| 5 | 2616 | 8599 | 7.153304 |
| 6 | 3003 | 11602 | 9.651428 |
| 7 | 3318 | 14920 | 12.411593 |
| 8 | 3552 | 18472 | 15.366418 |
| 9 | 3760 | 22232 | 18.494272 |
| 10 | 3968 | 26200 | 21.795157 |


## Visualization environment

| Dependency | Version |
|---|---|
| Python | 3.15.3 |
| NumPy | 2.5.5 |
| Matplotlib | 3.11.2 |
| Pillow | 13.0.0 |
| GDAL | 3.13.3 |

NumPy and GDAL are provided by Homebrew system
site-packages. Matplotlib is installed inside the
project virtual environment.

These versions record the tested environment and
are not a cross-platform dependency lock.

## Generated figures

1. Historical ignition distribution.
2. Final geographical fire state.
3. Simulated first arrival timestep.
4. Local geographical progression sequence.
5. Propagation growth and theoretical upper bound.
6. Detailed local spatial propagation.

All figures are exported at 300 DPI.

The visualization script reconstructs cumulative
propagation using persistent arrival records rather
than rerunning the simulation.

The selected local visualization window is centred
at row 992, column 2775, with radius 35 cells.

The window is 71 by 71 cells.

### Local visualization counts

| Timestep | Reached cells in local window |
|---:|---:|
| 0 | 9 |
| 2 | 116 |
| 4 | 356 |
| 6 | 714 |
| 8 | 1097 |
| 10 | 1462 |

The local window was selected for visualization
clarity and is not a representative statistical sample.

Local counts may include spread reaching the window
from initial sources outside it.

### Visualization refinement

- Replaced district-scale progression panels with
  detailed local progression panels.
- Improved local coordinate precision.
- Allocated separate colourbar axes.
- Clarified simulated versus observed fire terminology.
- Preserved all original propagation statistics.

The updated figures passed PNG integrity and
generated-file checksum checks.

## Reproduction

From the project root, with GDAL and the tested
Python dependencies available:

```bash
cmake -S . -B build/geo-release \
    -DCMAKE_BUILD_TYPE=Release \
    -DWILDFIRE_ENABLE_GDAL=ON \
    -DBUILD_TESTING=ON

cmake --build build/geo-release --parallel 4

ctest --test-dir build/geo-release --output-on-failure

build/geo-release/wildfire_historical_sim \
    data/processed/fuel/nainital_fuel_classes_aligned_utm44n.tif \
    data/processed/simulation/nainital_simulation_domain_mask.tif \
    data/processed/firms/nainital_initial_ignitions.csv \
    10 \
    results/geospatial/experiment_004

python3 scripts/visualize_simulation.py
```

Both generated output directories must not already
exist when reproducing the experiment. Preserve or
move existing results before regeneration.

## Scientific limitations

- Deterministic four-neighbour persistent-burning model.
- No physical fuel consumption or burn duration.
- No calibrated physical timestep.
- No weather-dependent propagation.
- Terrain hillshade is visualization only.
- No validated real-world arrival-time prediction.
- No operational wildfire warning claim.
- Modelled reached-cell area is not observed burned area.
- North arrows represent projected grid north.

## Output provenance

The visualization manifest records SHA-256 checksums
for all source rasters and generated figures.

### Source raster checksums

- arrival_time: `4c24d026b80881d71d5ea5b90515f00b10e72d05bedca70440972c231af6df03`
- fire_state: `44d433f99efc14fb44b23677ac035f0906924ef21ad1adc6e813d8cc8c40283c`
- initial_ignitions: `29ebf8909b61d213b499153b492337d259efe7adc00277f85d204de8884f7aa8`
- domain: `50bbe577bcc56c5f74c790444000827fe708b15a04f7b19446d990c3ce8554da`
- elevation: `ff5218f6ff243a8974fd4f69b29f9700d8fe6f6b65992171c59215cb2e5eabca`

### Generated file checksums

- 01_historical_ignitions.png: `b4003d09354f9304d4146be3e932f891833889b36618cd0254a3ce5b1fb8106b`
- 02_final_fire_state.png: `d1feb07dd89309fcacb66ce4cfdaf2099c79cd4143e4c6a96276bda00ef6aa31`
- 03_fire_arrival_time.png: `d17c1f82a019cc8ba450079b9c0a051dce89a43f4ac0a23fe30de52297aac7df`
- 04_geographical_progression.png: `055ab5f3dbfe4cf72c8085e510d6128b7286edcaffc053364c18e5e0e54d6872`
- 05_propagation_growth.png: `b8aa15c11685f594d89d24e28d85c91722f53c762e78784c7d6ad59d632eaed6`
- 06_local_fire_propagation.png: `3ca446555a5bcedc14e2ca86f0e5139eae7f67b8487ddb0c5e6ac82015e71be1`
- propagation_statistics.csv: `2f78d25ca0a0c1436ba1b6d222bef4053d2c2771fa8c007da90954cfd9210e26`


## Conclusion

Georeferenced wildfire simulation output and
reproducible scientific visualization have been
successfully implemented and validated.

The next development milestone is historical weather
acquisition and environmental spread modelling.
