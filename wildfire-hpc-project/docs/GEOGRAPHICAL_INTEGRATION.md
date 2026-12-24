# Geographical Input Integration

Date: 2026-12-24

Status: Fuel and domain initialization validated on macOS

## 1. Objective

Connect validated geographical preprocessing
outputs to the C++ wildfire simulation core.

Preserve the deterministic sequential reference
implementation and future HPC portability.

## 2. Source components

| File | Responsibility |
| --- | --- |
| include/GeoRaster.hpp | Raster metadata and Byte raster interface |
| src/GeoRaster.cpp | GDAL raster loading and alignment validation |
| include/GeoInitialization.hpp | Geographical initialization interface |
| src/GeoInitialization.cpp | Fuel and domain state classification |
| src/geo_init_main.cpp | Full geographical initialization validation |
| tests/test_geo_raster.cpp | Geographical correctness tests |

## 3. Build architecture

wildfire_core remains independent of GDAL.

The optional wildfire_geo static library
depends on wildfire_core and GDAL.

wildfire_geo_init links against wildfire_geo.

The existing wildfire_sim executable remains
the synthetic computational reference.

The WILDFIRE_ENABLE_GDAL CMake option
controls geographical support.

Default: OFF.

This preserves the ability to build the
simulation core without requiring GDAL.

## 4. Raster representation

RasterMetadata stores:

- Rows and columns.
- Six affine geotransformation coefficients.
- Projection WKT.
- Optional NoData value.

ByteRaster stores raster metadata and a
contiguous vector of unsigned 8-bit values.

Raster values use row-major indexing:

    index = row * columns + column

## 5. Raster loading

readByteRaster() performs:

- Read-only dataset opening.
- Single-band validation.
- Positive dimension validation.
- Byte data type validation.
- Geotransform availability checks.
- Finite coefficient checks.
- Projection availability checks.
- NoData retrieval.
- Storage capacity checks.
- Complete raster-band reading.

Dataset resources are managed using RAII.

GDAL headers are not exposed through the
public GeoRaster interface.

The initial loader does not support terrain
rasters requiring other numerical data types.

## 6. Spatial alignment

validateRasterAlignment() verifies:

- Positive dimensions.
- Matching rows and columns.
- Finite affine coefficients.
- Nonzero finite affine determinants.
- Semantically equivalent CRS.
- Exactly matching affine coefficients.

NoData designations are not required to match.

Strict affine matching is intentional for
the previously aligned simulation inputs.

Numerical conditioning of nearly singular
transformations is not independently tested.

## 7. Geographical state initialization

classifyGeographicalCell() maps domain
and fuel values to CellState.

Excluded cells take precedence.

Included fuel codes 6 and 7 are non-burnable.

Included fuel codes 1-5 and 8-10 are burnable.

Invalid included fuel codes and invalid
domain values are rejected.

These rules currently match the provisional
fuel_classes.yaml configuration.

Runtime YAML parsing is not implemented.
Future changes must synchronize both rules.

## 8. FireState integration

initializeGeographicalFireState() validates
metadata, NoData conventions and storage sizes.

It reuses FireState::initializeCell() to
initialize:

- Current cell state.
- Next cell state.
- Initial arrival record.

The propagation engine remains unchanged.

No fire ignition is introduced during this
initialization process.

## 9. Complexity

For N geographical cells:

| Operation | Complexity |
| --- | --- |
| Raster storage | O(N) |
| Full-band loading | O(N) data volume |
| Coordinate lookup | O(1) |
| Cell classification | O(1) |
| Full initialization | O(N) |
| Full validation scan | O(N) |

## 10. Estimated memory payload

Full reference grid: 9288592 cells.

| Array | Bytes per cell | MiB |
| --- | ---: | ---: |
| Current state | 1 | 8.86 |
| Next state | 1 | 8.86 |
| Arrival time | 4 | 35.43 |
| Fuel | 1 | 8.86 |
| Domain | 1 | 8.86 |
| Total | 8 | 70.87 |

Exact array payload: 74308736 bytes.

These estimates exclude environmental arrays,
GDAL caches, container overhead and other
process memory.

No peak memory benchmark is claimed.

## 11. Correctness testing

Geographical tests use small in-memory
GeoTIFF fixtures.

The geographical suite contains:

- 11 raster loading and access cases.
- 9 alignment validation cases.
- 8 geographical initialization cases.

Total: 28 geographical correctness cases.

Together with 43 core cases, the GDAL-enabled
configuration contains 71 documented cases.

## 12. Validation results

All four Debug and Release configurations
passed on the macOS development machine.

Full Nainital initialization performed
27865776 cell-level comparisons per
geographical build configuration.

All comparisons passed.

See [Experiment 002](EXPERIMENT_002.md)
for complete observed results.

## 13. HPC considerations

Geospatial I/O is separated from the core
numerical computation.

Future parallel implementations should avoid
unnecessary geographical I/O during timesteps.

The optional dependency strategy permits
core-only builds on systems without GDAL.

A portable geographical data export path
may be considered if required by PARAM.

PARAM deployment and scalability remain
unverified.

## 14. Next development checkpoint

Inspect historical FIRMS fire observations.

Implement coordinate transformation and
grid-cell mapping with explicit validation.

Reject ignition locations outside the
eligible geographical simulation domain.

Satellite fire detections must not be
represented as exact original ignition times
or locations without supporting evidence.
