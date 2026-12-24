# Experiment 002 - Full Nainital Geographical Initialization

Date: 2026-12-24

Status: PASSED IN DEBUG AND RELEASE ON MACOS

## 1. Objective

Validate initialization of the complete Nainital
geographical simulation grid using actual
processed fuel and simulation-domain rasters.

Verify consistency between Python geospatial
preprocessing and the C++ simulation engine.

## 2. Input datasets

- data/processed/fuel/nainital_fuel_classes_aligned_utm44n.tif
- data/processed/simulation/nainital_simulation_domain_mask.tif

The original input rasters remain unchanged.

## 3. Grid specification

| Parameter | Value |
| --- | --- |
| CRS | EPSG:32644 |
| Rows | 2456 |
| Columns | 3782 |
| Total cells | 9288592 |
| Fuel data type | Byte |
| Fuel NoData | 0 |
| Domain data type | Byte |
| Domain NoData | Not assigned |

Reported geotransformation coefficients:

    GT[0] = 291374.231496026
    GT[1] = 28.8415098241899
    GT[2] = 0
    GT[3] = 3276955.33026409
    GT[4] = 0
    GT[5] = -28.8430196741391

The raster is north-up with approximately
28.84-metre spatial resolution.

## 4. Implementation

The experiment uses wildfire_geo_init,
a separate geographical initialization
executable.

Processing stages:

1. Read fuel raster.
2. Read simulation domain mask.
3. Validate dimensions, CRS and geotransform.
4. Validate NoData conventions.
5. Validate raster storage sizes.
6. Classify each geographical cell.
7. Initialize both FireState buffers.
8. Initialize persistent arrival records.
9. Verify each initialized cell.
10. Compare aggregate results with the
    existing simulation grid contract.

No fire is ignited during this experiment.

## 5. Classification rules

| Domain | Fuel code | Initial state | Arrival |
| --- | --- | --- | --- |
| 0 | Any | Excluded | -1 |
| 1 | 6 or 7 | NonBurnable | -2 |
| 1 | 1-5 or 8-10 | Unburned | -3 |

Invalid domain values and invalid fuel codes
inside the included domain are rejected.

Domain exclusion takes precedence over
fuel classification.

## 6. Observed initialization results

| Parameter | Expected | Observed |
| --- | ---: | ---: |
| Rows | 2456 | 2456 |
| Columns | 3782 | 3782 |
| Total cells | 9288592 | 9288592 |
| Unburned | 4703126 | 4703126 |
| NonBurnable | 72846 | 72846 |
| Excluded | 4512620 | 4512620 |
| Burning | 0 | 0 |
| Burned | 0 | 0 |
| Valid domain | 4775972 | 4775972 |
| Initial timestep | 0 | 0 |

Domain coverage: 51.4176 percent.

All counts match the previously validated
simulation grid contract.

## 7. Observed fuel distribution

| Code | Fuel class | Cell count |
| --- | --- | ---: |
| 1 | Forest | 3949807 |
| 2 | Shrub | 38203 |
| 3 | Grass | 275280 |
| 4 | Cropland | 405098 |
| 5 | Sparse vegetation | 34478 |
| 6 | Built-up | 69502 |
| 7 | Snow or water | 3344 |
| 8 | Wetland | 260 |
| 9 | Mangrove | 0 |
| 10 | Moss or lichen | 0 |

All ten fuel-class counts match the Python
preprocessing reference.

## 8. Cell-level validation

Each build configuration performed:

| Validation | Comparisons | Mismatches |
| --- | ---: | ---: |
| Current state buffer | 9288592 | 0 |
| Next state buffer | 9288592 | 0 |
| Arrival array | 9288592 | 0 |
| Total | 27865776 | 0 |

Combined Debug and Release comparisons:

55731552, with zero observed mismatches.

## 9. Build validation

| Configuration | Suites | Cases |
| --- | --- | --- |
| Core Debug | 6/6 | 43/43 |
| Core Release | 6/6 | 43/43 |
| Geographical Debug | 7/7 | 71/71 |
| Geographical Release | 7/7 | 71/71 |

There are 71 distinct documented cases.

The four regression configurations represent
228 documented case executions.

Release optimization and active test
assertions were verified.

## 10. Output reproducibility

Geographical Debug and Release output
files are byte-for-byte identical.

SHA-256:

    e539e78950aaef2aec4c9fdc3c76f0c2d26206f68b65dbb400f92c88f9cf1228

The original synthetic simulation output
is identical across all four configurations.

Synthetic reference SHA-256:

    2a7fbe3c090ddc6a9898b1a53558e978aa124ce2516291b792fb3c3b6169aa70

The synthetic checksum matches the previous
arrival-time implementation checkpoint.

## 11. Validation environment

- Apple Silicon macOS, ARM64.
- Apple Clang 21.0.0.
- CMake 4.5.2.
- GDAL 3.13.3.
- C++17.

## 12. Reproducibility commands

Run from the project root:

    cmake -S . -B build/geo-release \
        -DCMAKE_BUILD_TYPE=Release \
        -DBUILD_TESTING=ON \
        -DWILDFIRE_ENABLE_GDAL=ON

    cmake --build build/geo-release --parallel 4

    ./build/geo-release/wildfire_geo_init \
        data/processed/fuel/nainital_fuel_classes_aligned_utm44n.tif \
        data/processed/simulation/nainital_simulation_domain_mask.tif

    (cd build/geo-release && ctest --output-on-failure)

## 13. Limitations

This experiment validates geographical
initialization, not physical wildfire spread.

- No ignition observations are introduced.
- No propagation timesteps are executed.
- Terrain values are not loaded into C++.
- Environmental spread factors remain pending.
- Fuel classification remains provisional.
- Runtime YAML fuel configuration is absent.
- PARAM compatibility remains unverified.
- HPC performance has not been benchmarked.
- Historical predictive accuracy is unverified.

## 14. Conclusion

Full geographical initialization passed.

All 9288592 cells were initialized according
to the existing fuel and domain rules.

Both state buffers and all arrival records
matched their expected values.

The sequential computational baseline
remains unchanged.

The next checkpoint is historical fire
observation mapping and ignition initialization.
