# Experiment 005 - Historical Weather Integration

## Date

26 December 2026

## Starting checkpoint

2b30686a735257921207cf362b927c7708056fca

## Objective

Integrate historical ERA5 atmospheric reanalysis into
the wildfire computational core through validated
preprocessing, spatial interpolation, temporal
interpolation and projected wind rotation.

Preserve the existing deterministic wildfire
propagation engine as an unchanged reference.

## Historical dataset

- Provider: ECMWF / Copernicus Climate Data Store.
- Product: ERA5 hourly data on single levels.
- Coverage: 20 April 2024 00:00 UTC through
  5 May 2024 23:00 UTC.
- Hourly timestamps: 384.
- Weather grid: 6 by 8.
- Spatial resolution: 0.25 degrees.
- Weather nodes: 48.
- Original scalar values: 73728.
- Standardized weather samples: 18432.
- North: 30.00 degrees.
- South: 28.75 degrees.
- West: 78.50 degrees.
- East: 80.25 degrees.

### Original variables

- u10: eastward wind component, m/s.
- v10: northward wind component, m/s.
- t2m: air temperature, Kelvin.
- d2m: dewpoint temperature, Kelvin.

### Derived quantities

- Wind speed.
- Wind-towards direction.
- Meteorological wind-from direction.
- Air temperature in Celsius.
- Dewpoint temperature in Celsius.
- Relative humidity using the Magnus approximation.

No humidity clipping was applied.

## Python implementation

- scripts/preprocess_era5.py
- scripts/weather_interpolation.py
- scripts/build_weather_mapping.py
- scripts/export_weather_binary.py

### Interpolation methodology

- Transform valid simulation cell centres from
  EPSG:32644 to EPSG:4326.
- Identify the four surrounding ERA5 nodes.
- Calculate bilinear interpolation fractions.
- Precompute local projected wind rotation.
- Interpolate weather temporally at native resolution.
- Interpolate original weather components spatially.
- Calculate nonlinear derived quantities afterwards.
- Reject queries outside available weather coverage.

## Spatial mapping

- Simulation dimensions: 2456 by 3782.
- Total rectangular cells: 9288592.
- Valid mapped cells: 4775972.
- All valid geographical cells mapped exactly once.
- Excluded cells have no mapping.
- Storage: 21 bytes per mapped cell.
- Mapping arrays: six.
- Mapping numerical storage: 100295412 bytes.
- Spatial weights stored in Float32.
- Interpolation arithmetic performed in Float64.

The mapping uses a structure-of-arrays layout.

The weather field is retained at its native spatial
resolution. Complete fine-resolution hourly weather
rasters are not stored.

## Portable weather binary

- Format signature: WFWTHR01.
- Version: 1.
- Explicit little-endian representation.
- Header size: 36 bytes.
- Numerical array sections: 11.
- Complete binary size: 100888344 bytes.
- Exact binary numerical read-back: PASS.

## C++ implementation

- include/WeatherData.hpp
- src/WeatherData.cpp
- tests/test_weather_data.cpp
- src/weather_validate_main.cpp

The WeatherData module belongs to wildfire_core
and introduces no GDAL or third-party C++
dependency.

The module supports:

- Validated binary loading.
- Exact-hour weather snapshots.
- Intermediate-hour temporal interpolation.
- Cell-specific bilinear interpolation.
- Projected wind rotation.
- Wind magnitude calculation.
- Temperature conversion.
- Relative humidity calculation.
- Direct mapped-position queries.
- Rejection of malformed binary inputs.
- Rejection of unmapped cells and invalid timestamps.

Weather snapshots must remain associated with their
original live, unmoved WeatherData object.

## Correctness results

### Python validation

- Complete original weather values: 73728.
- Missing numerical weather values: 0.
- Duplicate or missing hourly timestamps: 0.
- Controlled preprocessing checks: 8/8.
- Controlled interpolation checks: 31/31.
- Independent spatial comparisons: 4000.
- Historical ignition reference locations: 157.
- Full-domain weather evaluations: 9551944.
- Mapping archive arrays verified: 6/6.
- Binary sections verified: 11/11.

### C++ validation

| Configuration | CTest result |
|---|---|
| Core Debug | 8/8 |
| Core Release | 8/8 |
| Geographical Debug | 10/10 |
| Geographical Release | 10/10 |

Total CTest suite executions: 36/36.

Detailed weather correctness checks: 35/35.

### Historical Python-C++ comparison

- Historical reference cells: 157.
- Reference timestamps: 7.
- Reference records per build: 1099.
- Weather quantities per record: 9.
- Numerical comparisons per build: 9891.
- Combined Debug and Release comparisons: 19782.
- Numerical mismatches: 0.
- Absolute acceptance tolerance: 1e-9.

| Quantity | Maximum absolute discrepancy |
|---|---:|
| U10 | 8.881784197001e-16 |
| V10 | 4.440892098501e-16 |
| Temperature K | 5.684341886081e-14 |
| Dewpoint K | 5.684341886081e-14 |
| Projected eastward wind | 1.776356839400e-15 |
| Projected northward wind | 4.440892098501e-16 |
| Wind speed | 1.776356839400e-15 |
| Temperature Celsius | 5.684341886081e-14 |
| Relative humidity | 5.258016244625e-13 |

Debug and Release produced identical reported maximum
absolute errors.

These results establish numerical implementation
agreement, not meteorological or predictive accuracy.

## Preliminary performance

Weather binary loading and validation:

- Debug: 0.261711 seconds.
- Release: 0.0726115 seconds.

These are single-run local measurements.
They are not formal benchmarks or parallel speedup.

## Historical reference

26 April 2024 at 09:00 UTC, equivalent to 14:30 IST.

The original 157 historical ignition cells are
preserved.

## Reproduction

With the required raw ERA5 files and original
processed geographical inputs available:

    python3 scripts/preprocess_era5.py
    python3 scripts/weather_interpolation.py
    python3 scripts/build_weather_mapping.py
    python3 scripts/export_weather_binary.py

Preserve or move previously generated outputs before
reproduction because the scripts refuse overwriting.

    cmake -S . -B build/release -DCMAKE_BUILD_TYPE=Release -DWILDFIRE_ENABLE_GDAL=OFF -DBUILD_TESTING=ON

    cmake --build build/release --parallel 4

    ctest --test-dir build/release --output-on-failure

    build/release/wildfire_weather_validate data/processed/era5/cpp_input/nainital_weather_v1.bin data/processed/era5/cpp_input/weather_reference.csv

## Scientific and engineering limitations

- ERA5 is coarse-resolution historical reanalysis.
- Interpolation does not create new fine-resolution
  weather observations.
- Local mountain wind effects remain unresolved.
- Relative humidity is not vegetation fuel moisture.
- The physical wildfire spread model remains
  unimplemented.
- Physical simulation timestep remains uncalibrated.
- No operational arrival-time prediction is claimed.
- Parallel performance remains unmeasured.
- Binary provenance checks are performed externally.
- Geographical alignment must be verified before
  coupling the weather mapping with new raster inputs.

## Provenance

### Raw ERA5 datasets

- a126af594802fc12f48df500178bd131.nc
  - Period: April
  - Bytes: 185372
  - SHA256: `ce0d698f5ffe2714a247e8e7f60141ec3fde666daca076d811dd294d7e47d176`
- 7d723719030470129b5e6e99a9aaf621.nc
  - Period: May
  - Bytes: 113519
  - SHA256: `5b0bcee1e9bb601775d04b8a02e9cd41b52d8e24f81183fa18b497d9a3a44502`

### Processed weather files

- nainital_era5_hourly.csv: `7c27914aaba488c8c3653ec3cfa434b8857270df770d060e27361f26b578193b`
- nainital_era5_hourly.npz: `5c73a2af82acbce92eb3c8e2513ff3e76c7cba329d752dec5fe22244afe99762`

### Weather mapping files

- nainital_weather_mapping.npz: `334270e202f071a004c4e6d91c4ca78f679dda2b76f1dc6f55aa8ce779147907`
- ignition_weather_reference.csv: `8561f3fe610f89ba01d2f62eb161e3d5381c6a0ed06ad601cfc2e90429c7bfab`

### C++ portable input files

- nainital_weather_v1.bin: `1fa5e28bf2a3571e9a3808221f3c5154717bbcb14190b7ba83ba5adedb04ba7b`
- weather_reference.csv: `1eff554854039e820e6bad0d5a4902f482a6649cda1b1938c86cacca659ae591`


## Conclusion

Historical weather integration has passed Python,
binary read-back and C++ numerical validation.

The original deterministic wildfire simulation
remains unchanged.

Next milestone: environmental propagation with
fuel, terrain, directional wind influence and
explicit physical time accumulation.
