# Wildfire HPC Project – Development Progress Log

**Project:** HPC-Based Wildfire Early Warning and Decision Support System  
**Study Region:** Nainital District, Uttarakhand, India  
**Development Period:** December 2026  
**Technology Stack:** C++, Python, GDAL, OGR, NumPy, OpenMP, MPI, CUDA (subject to GPU availability)

---

## Session 01 – Geospatial Data Acquisition and Preparation

**Date:** 12 December 2026

### 1. Objective

Establish the geospatial foundation of the wildfire prediction project by acquiring administrative boundary data and land-cover data for the selected study region.

The objective was to prepare geographically consistent datasets that can later be used as environmental inputs for wildfire spread simulation.

### 2. Study Region Boundary Acquisition

**Source:** Survey of India administrative boundary dataset.

Original archive:

`data/raw/boundary/district_boundaries.zip`

Archive contents:
- `district_nwic.GeoJSON`

The archive was inspected using GDAL without extracting or modifying the original source archive.

Command:

```bash
ogrinfo -ro -so \
"/vsizip/$PWD/data/raw/boundary/district_boundaries.zip/district_nwic.GeoJSON" \
district_nwic
```

Results:
- Total district features: 733
- Geometry type: MultiPolygon
- Source CRS: EPSG:7755
- Coordinate reference system: WGS 84 / India NSF LCC

### 3. Nainital District Extraction

The Nainital district was selected using the following attributes:

- District: Nainital
- State: Uttarakhand

Filtering condition:

```sql
district = 'Nainital'
AND state_name = 'Uttarakhand'
```

The filtering operation returned exactly one feature.

Geometry validation was performed using:

```sql
ST_IsValid(geom)
```

Result: `1` (valid geometry).

The district area reported by the source projected geometry was approximately 3,869.87 km².

### 4. Boundary Output Generation

Two output formats were generated:

**GeoPackage:**

`data/processed/boundary/nainital_boundary.gpkg`

**GeoJSON:**

`data/processed/boundary/nainital_boundary.geojson`

The GeoJSON was transformed to EPSG:4326 for geographic interoperability.

Geographic extent:

- Longitude: 78.850893° E to 79.976824° E
- Latitude: 28.978435° N to 29.612035° N

Validation confirmed:
- Feature count: 1
- Geometry: MultiPolygon
- CRS: EPSG:4326 for GeoJSON

### 5. ESA WorldCover Acquisition

**Dataset:** ESA WorldCover 2021  
**Version:** V2.0.0  
**Resolution:** 10 metres (nominal)  
**Tile:** N27E078  
**Format:** GeoTIFF  
**CRS:** EPSG:4326  
**License:** CC BY 4.0

Source URL:

https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_N27E078_Map.tif

Downloaded file:

`data/raw/landcover/ESA_WorldCover_2021_N27E078.tif`

Original file size: approximately 98.8 MB.

The dataset was inspected using `gdalinfo`.

Original raster dimensions:

36,000 × 36,000 pixels.

Geographic coverage:

- West: 78° E
- East: 81° E
- South: 27° N
- North: 30° N

The Nainital district boundary was confirmed to fall within the downloaded tile.

### 6. Raster Clipping

The original WorldCover raster was clipped using the Nainital district boundary.

Tool: GDAL `gdalwarp`

Important processing parameters:

- `-cutline`: District boundary GeoPackage.
- `-cl`: Selected boundary layer.
- `-crop_to_cutline`: Crop to boundary bounding extent.
- `-dstnodata 0`: Set pixels outside the polygon to NoData.
- `-r near`: Nearest-neighbour resampling.
- `COMPRESS=DEFLATE`: Raster compression.

Output:

`data/processed/landcover/nainital_landcover_2021.tif`

Result:
- Dimensions: 13,510 × 7,602
- CRS: EPSG:4326
- Data type: Byte
- NoData: 0
- Output size: approximately 2.4 MB

The output was visually inspected in QGIS by overlaying the district boundary and raster.

### 7. Python Land-Cover Analysis

A Python analysis script was developed:

`scripts/landcover_analysis.py`

Libraries used:
- GDAL
- NumPy
- Python CSV module
- pathlib

The script performs the following operations:

1. Opens the clipped GeoTIFF.
2. Reads raster pixels into a NumPy array.
3. Excludes NoData pixels.
4. Identifies unique land-cover classes.
5. Counts pixels belonging to each class.
6. Calculates percentage distribution.
7. Exports results into CSV.

Output:

`results/landcover_statistics.csv`

**Observed results:**

| Land-cover class | Pixels | Percentage |
|---|---:|---:|
| Tree cover | 44,104,772 | 82.65% |
| Shrubland | 426,272 | 0.80% |
| Grassland | 3,083,140 | 5.78% |
| Cropland | 4,542,915 | 8.51% |
| Built-up | 774,055 | 1.45% |
| Bare/sparse vegetation | 390,657 | 0.73% |
| Permanent water | 39,149 | 0.07% |
| Herbaceous wetland | 2,976 | 0.01% |
| **Total** | **53,363,936** | **100%** |

These values represent the distribution of valid raster pixels, not yet the final area-weighted district statistics.

### 8. Coordinate Reference System Transformation

The clipped raster was reprojected from EPSG:4326 to:

**EPSG:32644 – WGS 84 / UTM Zone 44N**

Reason:

Geographic coordinates are expressed in degrees. A projected coordinate system with metre-based units is more appropriate for distance calculations, spatial modelling and wildfire propagation.

Processing parameters:
- Target CRS: EPSG:32644
- Target resolution: 10 × 10 metres
- Resampling: Nearest neighbour
- NoData: 0
- Compression: DEFLATE

Output:

`data/processed/landcover/utm/nainital_landcover_2021_utm44n.tif`

Verified output:
- Dimensions: 10,909 × 7,085
- Pixel size: 10 × -10 metres
- CRS: EPSG:32644
- Data type: Byte
- NoData: 0

The reprojection command completed successfully.

### 9. Environment Verification

The following tools were verified:

| Tool | Verified version/status |
|---|---|
| GDAL | 3.13.3 |
| OGR | 82 available drivers |
| NumPy | 2.5.5 |
| Python | Interpreter version requires final environment consistency check |
| QGIS | Successfully used for visualization |

### 10. Challenges and Observations

1. GDAL was initially unavailable in the terminal PATH. The installation and environment were subsequently configured.
2. The repository contained a nested project directory, which caused initial Git path confusion.
3. The `.gitignore` configuration excluded processed datasets. Documentation changes were committed, but processed binary files were not force-added.
4. The original boundary data used EPSG:7755, while WorldCover used EPSG:4326. GDAL and QGIS handled coordinate transformation.
5. Python GDAL emitted a FutureWarning concerning exception handling. Explicit GDAL exception configuration will be added.
6. The initial land-cover statistics are pixel-count based. Accurate area calculations and projected-grid validation remain pending.

### 11. Current Outputs

**Raw datasets**
- `data/raw/boundary/district_boundaries.zip`
- `data/raw/landcover/ESA_WorldCover_2021_N27E078.tif`

**Processed datasets**
- `data/processed/boundary/nainital_boundary.gpkg`
- `data/processed/boundary/nainital_boundary.geojson`
- `data/processed/landcover/nainital_landcover_2021.tif`
- `data/processed/landcover/utm/nainital_landcover_2021_utm44n.tif`

**Scripts**
- `scripts/landcover_analysis.py`

**Results**
- `results/landcover_statistics.csv`

### 12. Pending Work

- Validate land-cover class distribution after reprojection.
- Calculate area-weighted land-cover statistics in km².
- Generate a land-cover visualization with a proper legend.
- Document fuel classification assumptions.
- Acquire elevation data (DEM).
- Derive terrain slope and aspect.
- Acquire relevant historical fire observations.
- Prepare environmental inputs for wildfire simulation.

### 13. Session Conclusion

The geospatial foundation for the selected Nainital study region has been established.

Administrative boundary extraction, land-cover acquisition, raster clipping, initial statistical analysis and projected raster generation have been completed.

The prepared datasets will form the initial environmental foundation for subsequent wildfire modelling and HPC implementation.

**Status:** Geospatial foundation established; further validation and environmental data acquisition pending.



### 14 December 2026 – Fuel Classification and UTM Processing

**Completed:**
- Created a YAML-based fuel classification configuration.
- Defined 10 simplified fuel categories.
- Implemented WorldCover-to-fuel mapping using Python, GDAL and NumPy.
- Generated the initial geographic fuel classification raster (EPSG:4326).
- Generated a separate projected fuel classification raster (EPSG:32644).
- Confirmed 10 m spatial resolution for the projected raster.
- Exported separate geographic and projected fuel statistics.
- Verified the consistency of fuel-class distributions across both outputs.

**Projected raster statistics:**
- Dimensions: 10,909 × 7,085.
- Valid pixels: 39,891,625.
- Forest coverage: approximately 82.64%.
- Grass coverage: approximately 5.78%.
- Cropland coverage: approximately 8.52%.

**Technical decisions:**
- Retained the original geographic raster.
- Selected EPSG:32644 for metric-based simulation processing.
- Kept fuel spread coefficients provisional pending calibration.

**Next milestone:**
Elevation data acquisition and processing (DEM), followed by spatial alignment with the fuel classification raster.


### 14 December 2026 - SRTM Data Acquisition and Validation

- Downloaded four SRTM 1 Arc-Second Global tiles
  from USGS EarthExplorer.
- Stored original GeoTIFF files under
  data/raw/elevation/tiles/.
- Validated all four tiles using GDAL.
- Confirmed dimensions: 3601 x 3601 pixels.
- Confirmed horizontal CRS: EPSG:4326.
- Confirmed angular resolution: 1 arc-second.
- Confirmed geographic coverage of Nainital district.
- Pending: NoData and elevation-value validation.
- Next: Build elevation mosaic and crop to district boundary.


### SRTM Validation and Mosaic Creation

- Validated four SRTM GeoTIFF tiles.
- Confirmed raster data type: Int16.
- Confirmed CRS: EPSG:4326.
- Confirmed resolution: 1 arc-second.
- Confirmed NoData value: -32767.
- Created a virtual elevation mosaic using gdalbuildvrt.
- Preserved source and destination NoData values.
- Next: Reproject and crop elevation mosaic to Nainital.
### 15 December 2026 – Terrain Processing and Raster Grid Alignment

**Completed:**

- Created an SRTM virtual elevation mosaic from four 1 Arc-Second tiles.
- Clipped the elevation mosaic to the Nainital district boundary.
- Reprojected the DEM from EPSG:4326 to UTM Zone 44N (EPSG:32644).
- Generated terrain slope using GDAL.
- Generated terrain aspect using GDAL.
- Resampled the 10 m fuel classification raster to the DEM grid.
- Used nearest-neighbour resampling to preserve categorical fuel-class values.
- Validated the spatial alignment of DEM, slope, aspect and fuel rasters.

**DEM output:**

- File: data/processed/elevation/nainital_dem_utm44n.tif
- Dimensions: 3782 × 2456 pixels.
- CRS: EPSG:32644.
- Pixel size: approximately 28.84 m.
- Data type: Int16.
- NoData: -9999.
- Minimum elevation: 210 m.
- Maximum elevation: 2632 m.
- Mean elevation: approximately 883.14 m.

**Slope output:**

- File: data/processed/elevation/nainital_slope.tif
- Data type: Float32.
- Minimum: 0 degrees.
- Maximum: approximately 72.33 degrees.
- Mean: approximately 15.42 degrees.
- NoData: -9999.

**Aspect output:**

- File: data/processed/elevation/nainital_aspect.tif
- Data type: Float32.
- Minimum: 0 degrees.
- Maximum: approximately 359.81 degrees.
- Mean: approximately 182.06 degrees.
- NoData: -9999.
- Aspect represents terrain orientation in degrees. Its arithmetic mean should not be interpreted as evidence of a dominant facing direction because aspect is a circular variable.

**Aligned fuel raster:**

- File: data/processed/fuel/nainital_fuel_classes_aligned_utm44n.tif
- Original resolution: 10 m.
- Output resolution: approximately 28.84 m.
- Resampling method: nearest neighbour.
- Data type: Byte.
- Valid class range: 1–8.
- NoData: 0.

**Common simulation grid validation:**

All four rasters have identical:

- Dimensions: 3782 × 2456.
- CRS: EPSG:32644.
- Origin: approximately (291374.2315, 3276955.3303).
- Pixel width: approximately 28.8415 m.
- Pixel height: approximately -28.8430 m.

This establishes a common spatial grid for subsequent simulation development.

**Technical decisions and limitations:**

- Selected the projected DEM grid as the reference grid for terrain and fuel inputs.
- Used bilinear resampling for continuous elevation data during reprojection.
- Used nearest-neighbour resampling for categorical fuel data.
- Fine-scale fuel variations from the original 10 m raster may be lost during resampling to approximately 29 m.
- Matching grid metadata confirms spatial alignment but does not independently establish pixel-by-pixel NoData mask consistency.
- The resulting datasets are research and simulation inputs, not operational wildfire forecasts.

**Next milestone:**

- Complete final input-data quality checks.
- Define the simulation grid and cell-state representation in C++.
- Implement a sequential wildfire spread baseline.
- Introduce wind and terrain effects after establishing the baseline model.

---

## 2026-12-16 - Final Raster Input Validation

### Objective

Complete geospatial input quality validation before
starting sequential C++ simulation development.

### Work completed

- Verified local Python and GDAL environment.
- Confirmed existing fuel classification configuration.
- Implemented scripts/validate_simulation_inputs.py.
- Verified spatial alignment of all four input rasters.
- Validated fuel codes and terrain value ranges.
- Quantified cross-raster NoData inconsistencies.
- Identified undefined aspect on flat terrain.
- Generated a common binary simulation-domain mask.
- Reopened and verified the generated mask.
- Documented the simulation-grid contract.

### Results

- Grid dimensions: 2456 x 3782
- Total cells: 9288592
- CRS: EPSG:32644
- Unknown fuel codes: 0
- Invalid slope values: 0
- Invalid aspect values: 0
- Original inconsistent cells: 35789
- Flat cells preserved: 14435
- Remaining inconsistent cells excluded: 21354
- Valid simulation domain: 4775972
- Excluded cells: 4512620
- Burnable cells: 4703126
- Non-burnable cells: 72846
- Domain coverage: 51.4176%

### Generated files

- scripts/validate_simulation_inputs.py
- data/processed/simulation/nainital_simulation_domain_mask.tif
- docs/SIMULATION_GRID_CONTRACT.md

### Technical decision

Preserve valid flat-terrain cells when aspect is
undefined. Exclude cells with incomplete required
inputs. Keep domain validity separate from fuel
burnability.

This decision remains subject to mentor review.

### Validation status

PASSED

### Next development checkpoint

Begin sequential C++ simulation foundation using
a small controlled test grid.

Retain the agreed four-neighbour baseline,
synchronous double-buffered updates,
wind-dependent diagonal extension,
and subsequent OpenMP and MPI parallelization.

No C++ simulation implementation was performed
during this session.

---

## 2026-12-17 - Sequential C++ Simulation Foundation

### Objective

Implement and verify the fundamental Grid and
FireState modules before introducing fire spread.

### Work completed

- Verified C++17 compiler compatibility.
- Implemented one-byte CellState enumeration.
- Implemented contiguous row-major Grid storage.
- Added checked indexing and boundary handling.
- Implemented independent current and next buffers.
- Implemented constant-time buffer role switching.
- Added timestep bookkeeping.
- Implemented automated correctness tests.
- Executed Grid regression tests.
- Documented the C++ simulation foundation.

### Technical decisions

- Use C++17 and standard-library containers.
- Use one-byte fire-state representation.
- Use contiguous row-major storage.
- Keep the current buffer read-only during updates.
- Switch buffer indices instead of copying arrays.
- Require complete next-buffer writes before advancing.

### Validation results

- Grid tests: 7/7 passed.
- FireState tests: 7/7 passed.
- Grid regression tests: passed.
- Compiler warnings reported: 0.
- Total distinct correctness tests: 14/14 passed.

### Generated files

- include/CellState.hpp
- include/Grid.hpp
- include/FireState.hpp
- src/Grid.cpp
- src/FireState.cpp
- tests/test_grid.cpp
- tests/test_fire_state.cpp
- docs/CPP_SIMULATION_FOUNDATION.md

### Validation status

PASSED

### Next development checkpoint

Implement the deterministic four-neighbour
SpreadModel and verify synchronous propagation
using small controlled test grids.

Actual wildfire propagation has not yet been
implemented.

---

## 2026-12-18 - Sequential Wildfire Propagation

### Objective

Complete and verify the initial sequential
deterministic wildfire simulation engine.

### Work completed

- Implemented four-neighbour SpreadModel.
- Implemented synchronous propagation rules.
- Implemented SequentialRunner.
- Created the standalone simulation executable.
- Executed the 9 x 9 synthetic experiment.
- Completed Grid and FireState regression tests.
- Verified propagation and boundary handling.
- Verified non-burnable and excluded cells.
- Verified multiple ignition sources.
- Verified forward and reverse traversal agreement.
- Verified complete experiment spatial states.
- Documented the sequential simulation.
- Recorded Experiment 001.

### Technical decisions

- Preserve four-neighbour baseline propagation.
- Use guaranteed ignition temporarily.
- Preserve burning states until physical burning
  duration is defined.
- Keep propagation rules separate from execution.
- Verify complete cell-state grids rather than
  relying only on aggregate counts.

### Validation results

- Grid: 7/7 passed.
- FireState: 7/7 passed.
- SpreadModel: 8/8 passed.
- SequentialRunner: 4/4 passed.
- Extended correctness: 4/4 passed.
- Total: 30/30 tests passed.
- Compiler warnings reported: 0.
- Standalone simulation: successful.
- Experiment 001: passed.
- Complete experiment comparisons: 1053 passed.
- Traversal-order comparisons: 1188 passed.

### Generated files

- include/SpreadModel.hpp
- include/SequentialRunner.hpp
- src/SpreadModel.cpp
- src/SequentialRunner.cpp
- src/main.cpp
- tests/test_spread_model.cpp
- tests/test_sequential_runner.cpp
- tests/test_simulation_correctness.cpp
- docs/SEQUENTIAL_SIMULATION.md
- docs/EXPERIMENT_001.md

### Validation status

PASSED

### Next development checkpoint

Establish a reproducible build and test workflow
before implementing arrival timestep tracking
and real-world environmental input integration.

Physical wildfire predictive accuracy and HPC
performance have not yet been established.

---

## 2026-12-21 - Permanent CMake Build System

### Objective

Establish a reproducible build and correctness
testing workflow before extending the sequential
wildfire simulation engine.

### Work completed

- Installed CMake 4.5.2.
- Created the root CMakeLists.txt.
- Configured C++17 and strict compiler warnings.
- Created the wildfire_core static library.
- Configured the wildfire_sim executable.
- Registered five correctness suites with CTest.
- Implemented separate Debug and Release builds.
- Preserved runtime assertions in Release tests.
- Verified compiler flags for all test targets.
- Compared Debug and Release simulation outputs.
- Verified Git exclusions for build artifacts.
- Updated project and test documentation.

### Technical decisions

- Minimum CMake version: 3.16.
- Reusable static simulation library.
- Separate Debug and Release directories.
- Preserve existing sequential behaviour.
- Retain C++17 and strict compiler warnings.
- Keep runtime assertions active in tests.
- Use Release builds for future benchmarking.
- Exclude generated build artifacts from Git.

### Validation results

- Debug build: successful.
- Release build: successful.
- Debug suites: 5/5 passed.
- Release suites: 5/5 passed.
- Correctness cases: 30/30 in each configuration.
- Compiler warnings reported: 0.
- Release optimization: -O3 verified.
- Release test assertions: verified for all suites.
- Standalone simulation: successful.
- Debug and Release outputs: identical.
- Generated build artifacts: correctly ignored.
- Existing simulation source files: unchanged
  according to project Git status.

### Validation environment

- Apple Silicon macOS (ARM64).
- Apple Clang 21.0.0.
- CMake 4.5.2.
- Unix Makefiles generator.

### Generated files

- CMakeLists.txt

### Updated files

- README.md
- tests/README.md
- docs/PROGRESS_LOG.md

### Validation status

PASSED ON MACOS

PARAM compatibility remains pending.

### Next development checkpoint

Implement arrival timestep tracking while
preserving deterministic four-neighbour
propagation and synchronous updates.

Verify first ignition timesteps, permanent
arrival records, excluded cells, non-burnable
cells, multiple ignition sources, and the
complete synthetic Experiment 001.

Subsequently integrate the validated Nainital
geographical inputs.

Physical predictive accuracy and HPC
performance remain unverified.

---

## 2026-12-24 - Arrival-Time Tracking

### Objective

Implement and validate persistent first
ignition timestep records while preserving
the sequential propagation baseline.

### Work completed

- Introduced signed 32-bit ArrivalTime.
- Implemented arrival sentinel values.
- Added contiguous persistent arrival storage.
- Implemented arrival initialization.
- Added checked read-only arrival access.
- Implemented committed arrival recording.
- Preserved first ignition records.
- Added timestep overflow protection.
- Implemented standalone arrival matrix output.
- Added 13 arrival-time correctness tests.
- Extended complete experiment validation.
- Extended traversal independence validation.
- Verified Debug and Release equivalence.
- Updated technical documentation.

### Technical decisions

- Store one arrival record per simulation cell.
- Preserve synchronous double buffering.
- Record ignition only during advancement.
- Preserve the earliest committed ignition.
- Keep arrival storage separate from state buffers.
- Represent unknown prior arrivals explicitly.
- Preserve the existing four-neighbour rules.
- Print the arrival matrix after simulation.
- Retain computational timestep semantics.

### Validation results

- Debug build: successful.
- Release build: successful.
- Debug suites: 6/6 passed.
- Release suites: 6/6 passed.
- Correctness cases: 43/43 per configuration.
- Arrival-time cases: 13/13 per configuration.
- Experiment state comparisons: 1053 passed.
- Experiment arrival comparisons: 1053 passed.
- Traversal state comparisons: 1188 passed.
- Traversal arrival comparisons: 1188 passed.
- Final arrival matrix: 81/81 matches.
- Compiler warnings reported: 0.
- Release optimization: verified.
- Release test assertions: verified.
- Debug and Release outputs: identical.
- SHA-256 output checksums: identical.
- Tracked-file whitespace check: passed.
- New test file whitespace check: passed.

Spatial comparison counts apply to each
validated build configuration.

### Experiment 001 arrival summary

- Reached cells: 72.
- Unreached cells: 0.
- Non-burnable cells: 5.
- Excluded cells: 4.
- Unknown prior arrivals: 0.
- Latest arrival timestep: 12.
- Total classified cells: 81.

### Memory considerations

The full Nainital reference grid contains
9288592 cells.

Estimated cell-storage payload:

- Double-buffered states: 17.72 MiB.
- Arrival array: 35.43 MiB.
- Combined: 53.15 MiB.

These estimates exclude environmental inputs
and other simulation overhead.

Arrival recording adds an O(N) traversal
to each timestep advancement.

### Generated files

- tests/test_arrival_time.cpp
- docs/ARRIVAL_TIME_TRACKING.md

### Updated files

- CMakeLists.txt
- include/FireState.hpp
- src/FireState.cpp
- src/main.cpp
- tests/test_simulation_correctness.cpp
- README.md
- tests/README.md
- docs/ARCHITECTURE.md
- docs/CPP_SIMULATION_FOUNDATION.md
- docs/EXPERIMENT_001.md
- docs/PROGRESS_LOG.md

### Validation status

PASSED ON MACOS

### Remaining limitations

- Physical timestep calibration is pending.
- Overflow-boundary testing is pending.
- Arrival-recording overhead is unmeasured.
- PARAM compatibility is unverified.
- Parallel correctness is unverified.
- Historical predictive accuracy is unverified.

### Next development checkpoint

Inspect the validated Nainital geographical
inputs and establish their integration with
the sequential C++ simulation.

Preserve the existing grid contract and
verified arrival-time behaviour.

---

## 2026-12-24 - Geographical Input Integration

### Objective

Connect validated Nainital fuel and domain
rasters to the C++ simulation engine.

### Work completed

- Verified GDAL C++ compilation and linking.
- Implemented optional GDAL build support.
- Implemented reusable Byte raster loading.
- Implemented raster metadata storage.
- Implemented spatial alignment validation.
- Implemented fuel and domain classification.
- Integrated geographical inputs with FireState.
- Implemented standalone geographical validation.
- Added 28 geographical correctness cases.
- Initialized the complete Nainital grid.
- Verified all four build configurations.
- Documented Experiment 002.

### Technical decisions

- Keep wildfire_core independent of GDAL.
- Keep geographical support optional.
- Use contiguous row-major raster storage.
- Compare CRS semantically.
- Compare affine coefficients exactly.
- Preserve distinct NoData conventions.
- Apply domain exclusion before fuel classification.
- Preserve the original synthetic reference.
- Initialize geographical states without ignition.

### Validation results

- Distinct correctness cases: 71/71.
- All four regression configurations: passed.
- Total suite executions: 26/26.
- Documented case executions: 228/228.
- Full-grid cells: 9288592.
- Unburned: 4703126.
- Non-burnable: 72846.
- Excluded: 4512620.
- Valid domain: 4775972.
- Domain coverage: 51.4176 percent.
- All ten fuel-class counts: matched.
- Full-grid comparisons per configuration: 27865776.
- Combined full-grid comparisons: 55731552.
- Observed full-grid mismatches: zero.
- Geographical Debug and Release outputs: identical.
- Synthetic outputs across all configurations: identical.
- Previous synthetic reference checksum: preserved.

### Generated implementation files

- include/GeoRaster.hpp
- include/GeoInitialization.hpp
- src/GeoRaster.cpp
- src/GeoInitialization.cpp
- src/geo_init_main.cpp
- tests/test_geo_raster.cpp

### Generated documentation

- docs/GEOGRAPHICAL_INTEGRATION.md
- docs/EXPERIMENT_002.md

### Validation status

PASSED ON MACOS

### Remaining limitations

- Historical ignition mapping remains pending.
- Terrain loading remains pending.
- Environmental spread rules remain pending.
- Physical timestep calibration remains pending.
- PARAM compatibility remains unverified.
- HPC performance remains unmeasured.
- Historical predictive accuracy remains unverified.

### Next development checkpoint

Inspect historical FIRMS observations and
implement geographical coordinate mapping
and eligible ignition initialization.


## 25 December 2026 — Historical Fire Integration Completed

**Experiment 003: Historical geographical propagation**

- Acquired three NASA FIRMS VIIRS Collection 2 historical datasets.
- Inspected 10,803 active-fire observations covering 20 April–5 May 2024.
- Implemented WGS84-to-UTM coordinate transformation and inverse affine raster mapping.
- Identified 4,949 valid domain observations and 4,937 burnable candidate observations.
- Selected 157 unique initial burning cells from the 26 April 2024, 07:00–09:00 UTC observation window.
- Implemented strict C++ ignition CSV loading and all-or-nothing initialization.
- Integrated historical initialization with the existing sequential C++ simulation.
- Corrected an initial validation assumption to preserve the established persistent-burning model.
- Successfully executed ten simulation timesteps over 9,288,592 geographical cells.
- Final reached cells: 26,200.
- Newly reached cells: 26,043.
- All four build configurations passed, with 30/30 CTest suite executions successful.
- Independent BFS validation completed with zero mismatches.
- Combined full-grid state, buffer and arrival comparisons: 167,194,656.
- Sequential Debug propagation runtime: 4.1936 seconds.
- Sequential Release propagation runtime: 0.738473 seconds.
- Original simulation engine preserved.

**Status:** Historical fire integration and engineering correctness validation completed.

**Next milestone:** Georeferenced fire-state and arrival-time output, followed by geographical visualization and environmental fire-spread modelling.

**Limitations:** Physical timestep duration, predictive accuracy, weather-dependent spread and operational warning capability remain uncalibrated or unimplemented.

## 26 December 2026 - Experiment 004 completed

- Implemented reusable C++ geographical output module.
- Preserved exact geographical metadata.
- Exported three validated GeoTIFF datasets.
- Completed 27,865,776 raster pixel comparisons.
- Observed zero raster mismatches.
- Passed all four build configurations.
- Passed 32/32 CTest suite executions.
- Independently validated all geographical outputs.
- Preserved 157 historical initial burning cells.
- Verified 26,200 reached cells after ten timesteps.
- Modelled reached-cell area: 21.795157 km2.
- Recorded complete arrival histogram.
- Generated six scientific figures at 300 DPI.
- Improved local progression maps and colourbar layout.
- Verified generated-file checksums.
- Preserved the original simulation engine.

Status: Geographical output and visualization complete.

Next: Historical ERA5 weather acquisition and
environmental fire-spread modelling.

Physical timestep duration remains uncalibrated.

## 26 December 2026 - Experiment 005 completed

- Acquired April and May ERA5 historical datasets.
- Validated 384 hourly timestamps.
- Verified 73728 original weather values.
- Generated 18432 standardized weather samples.
- Implemented spatial and temporal interpolation.
- Mapped 4775972 valid geographical cells.
- Implemented projected wind rotation.
- Generated a portable 100888344-byte weather binary.
- Verified all 11 binary sections exactly.
- Implemented GDAL-independent C++ WeatherData.
- Passed all four build configurations.
- Passed 36/36 CTest suite executions.
- Passed 35/35 detailed C++ weather checks.
- Completed 19782 Python-C++ numerical comparisons.
- Observed zero numerical mismatches.
- Maximum numerical discrepancy: 5.258016244625e-13.
- Preserved the original propagation engine.

Next: Environment-dependent propagation modelling.

Physical simulation timestep remains uncalibrated.

## 26 December 2026 - Experiments 006 and 007 completed

- Implemented environmental spread-rate calculations.
- Passed 40 controlled environmental checks.
- Implemented physical directed-edge accumulation.
- Passed 34 controlled propagation checks.
- Passed all 44 CTest suite executions.
- Preserved the original deterministic engine.
- Verified wind-dependent diagonal eligibility.
- Verified barrier and corner-cutting prevention.
- Verified persistent modelled arrival times.
- Created the project mathematical foundations handbook.

Next: full Nainital environmental simulation.

Physical parameters and predictive arrival times
remain uncalibrated.

## 27 December 2026 — Experiment 008 technical stages completed

- Added signed Int16 geographical elevation reader and full-grid environmental initializer.
- Validated 9,288,592 DEM cells; no missing valid-domain elevations.
- Passed 120,751,696 initialization property comparisons with zero mismatches; constructed full physical runner.
- Repeated 9,891 Python–C++ weather comparisons with zero mismatches.
- Evaluated 291,334,292 weather samples and 2,622,008,628 finiteness checks; no invalid humidity or wind magnitude tolerance failures.
- Integrated historical weather, ignition, terrain and fuel into the sequential environmental driver.
- First physical update reached 18 new cells; completed 1800-second historical simulation.
- At dt30, 26,880 final reached cells, 7.944268 s propagation without export, 8.82 s wall time.
- Added physical arrival-seconds GeoTIFF output; all three runs passed 111,463,104 read-back comparisons in total.
- Generated five geographical/quantitative figures and four sensitivity figures.
- Compared dt30/dt15/dt10: 26,880 / 28,744 / 29,449 reached cells; 15 vs 10 s IoU 0.975590712 and arrival MAE 20.963086 s.
- Archived 22 evidence files (nine figures, six CSVs, two original logs, five provenance JSON files).
- Extended mathematical handbook to 54 sections and added experiment report, benchmarking and validation documentation.
- Preserved the deterministic reference and GDAL-independent core.

Status: Experiment 008 technical stages and numerical sensitivity completed. Final repository regression, evidence verification, staging, commit and push pending. Latest reported geographical/standard CTest suites: 13/13 and 10/10.

Next: OpenMP shared-memory parallelization against the sequential baseline, with full-array equivalence. Scientific convergence, historical predictive calibration, operational warning and formal parallel benchmarks remain outstanding.

## 2026-12-28 - Experiment 009 OpenMP completed

- Verified OpenMP and MPI toolchains.
- Implemented shared-memory environmental propagation.
- Parallelized four major computation regions.
- Completed worker exception correctness tests.
- Validated 30, 15 and 10-second geographical outputs.
- Completed 668,778,624 geographical comparisons.
- Observed zero numerical mismatches.
- Archived 50 measured runs and five warm-ups.
- Achieved 4.1023x median propagation speedup.
- Reduced propagation runtime by 75.62 percent.
- Generated six performance figures in PNG and SVG formats.
- Extended mathematical foundations through Section 68.

Next: MPI distributed-memory implementation.

## 2026-12-28 - Experiment 010 MPI completed

- Implemented distributed row decomposition and halo exchange.
- Preserved the original computational engine.
- Implemented the distributed environmental runner.
- Integrated portable geographical input and distributed MPI-IO.
- Validated 30, 15 and 10-second historical simulations.
- Completed 966,013,568 repeated geographical comparisons.
- Observed zero geographical mismatches.
- Reconstructed and validated all 52 GeoTIFF products.
- Deployed the native MPI application to PARAM Rudra.
- Verified cross-platform geographical output checksums.
- Resolved training QoS and compute-node measurement limitations.
- Completed 60 formal strong and weak scaling executions.
- Achieved 2.9103x best median propagation speedup.
- Achieved 72.76 percent four-rank parallel efficiency.
- Achieved 94.44 percent four-rank two-node weak scaling efficiency.
- Generated nine performance figures in PNG and SVG formats.
- Archived experimental evidence and statistical summaries.
- Extended the mathematical foundations handbook.
- Passed 24/24 MPI/GDAL regression tests.
- Passed 25/25 combined CPU/GDAL regression tests.

Computational implementation and formal performance evaluation
are complete within the authorized resource limits.

Next: CUDA GPU allocation verification and independent
GPU execution implementation.

Physical model calibration remains experimental.

## CPU runner closure - 2026-12-30

Completed:

- Corrected historical MPI runner log validation.
- Corrected CPU and MPI output directory handling.
- Corrected MPI reconstruction reference raster path.
- Added 12 permanent Python regression tests.
- Registered the Python suite with CTest.
- Passed all 26 combined CTest entries.
- Completed an uninterrupted CPU demonstration.
- Verified 74,308,736 comparisons with zero mismatches.
- Completed all twenty demonstration benchmark executions.
- Preserved checksummed demonstration evidence.

The MPI baseline remains v0.4.0-mpi-environmental.

Next development stage: complete CUDA environmental
wildfire implementation, correctness validation,
formal benchmarking and universal runner integration.

The CUDA numerical smoke test is already validated
on PARAM NVIDIA A100 80GB, job 196770. Full CUDA
wildfire computational equivalence remains pending.

## 2026-12-30 - Experiment 011 CUDA implementation

Completed optional CUDA propagation, historical portable-grid application,
portable sequential reference, GPU regression tests, PARAM direct compilation,
full historical equivalence, formal repeated benchmarking, statistical figures,
permanent build and Slurm scripts, imported-evidence and live runner modes,
27/27 MacBook CTest entries, independent live deployment and selected evidence
preservation. Original tracked CPU computational sources were preserved.

Formal propagation speedup: 198.154390x. Application speedup: 8.566038x.
Validated jobs: 196870, 196876, 196884, 196913.

Remaining closure: comprehensive mathematical documentation, final audit,
Git checkpoint. Known limitations: experimental physical calibration and
unverified CUDA-enabled CMake compilation.

## 2026-12-30 — Mathematical reference and source audit

Extended the existing mathematical foundations through Experiment 011.
Preserved earlier experimental derivations, added CUDA indexing, candidate
compaction, memory/transfer accounting, numerical comparison counts,
formal speedup mathematics and the cross-backend source index.
Reviewed the 121-file source snapshot; its SHA-256 matches the MacBook
archive. All 26 CPU/CUDA orchestration unit tests passed on the extracted
snapshot. All 20 Python sources parsed and five PARAM scripts passed
Bash syntax checks. See `FINAL_SOURCE_AUDIT.md` for scope and limitations.

Remaining closure: verify local and staged source/evidence integrity,
regression status, final commit, push and annotated CUDA baseline tag.
