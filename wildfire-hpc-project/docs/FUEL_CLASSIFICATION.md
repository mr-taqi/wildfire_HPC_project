# Fuel Classification Implementation

**Project:** HPC-Based Wildfire Early Warning and Decision Support System  
**Study Area:** Nainital District, Uttarakhand, India  
**Implementation Date:** 14 December 2026  
**Data Source:** ESA WorldCover 2021  
**Implementation Status:** Initial classification completed; projected simulation raster pending validation.

## 1. Objective

The objective of this implementation is to convert ESA WorldCover land-cover classes into simplified fuel categories that can be consumed by the wildfire propagation model.

The original land-cover raster is preserved. A separate fuel classification raster is generated for simulation purposes.

## 2. Input Dataset

- Dataset: ESA WorldCover 2021.
- Original spatial resolution: 10 metres.
- Original geographic CRS: EPSG:4326.
- Study region: Nainital district.
- Input raster: `nainital_landcover_2021.tif`.
- Valid input pixels: 53,363,936.

## 3. Methodology

The implementation uses Python, GDAL, NumPy and PyYAML.

Processing stages:

1. Load fuel classification rules from YAML.
2. Open the input GeoTIFF using GDAL.
3. Read raster pixels into a NumPy array.
4. Identify valid pixels and exclude NoData.
5. Map WorldCover codes to fuel categories.
6. Generate a new classified raster.
7. Preserve source geotransform and CRS.
8. Export fuel statistics to CSV.

Unknown input classes are rejected rather than silently assigned.

## 4. Fuel Classification Scheme

| Fuel code | Category | Burnable | Initial spread factor |
|---|---|---|---:|
| 1 | Forest | Yes | 1.0 |
| 2 | Shrub | Yes | 1.2 |
| 3 | Grass | Yes | 1.1 |
| 4 | Cropland | Yes | 0.6 |
| 5 | Sparse vegetation | Yes | 0.2 |
| 6 | Built-up | No | 0.0 |
| 7 | Snow / water | No | 0.0 |
| 8 | Wetland | Yes | 0.3 |
| 9 | Mangrove | Yes | 0.8 |
| 10 | Moss / lichen | Yes | 0.4 |

The spread factors are provisional relative coefficients. They are not experimentally calibrated rates of fire propagation.

## 5. Initial Processing Results

Total valid classified pixels: **53,363,936**

| Category | Pixel count | Percentage |
|---|---:|---:|
| Forest | 44,104,772 | 82.6490% |
| Shrub | 426,272 | 0.7988% |
| Grass | 3,083,140 | 5.7776% |
| Cropland | 4,542,915 | 8.5131% |
| Sparse vegetation | 390,657 | 0.7321% |
| Built-up | 774,055 | 1.4505% |
| Snow / water | 39,149 | 0.0734% |
| Wetland | 2,976 | 0.0056% |
| Mangrove | 0 | 0% |
| Moss / lichen | 0 | 0% |

The study area is predominantly classified as tree cover.

## 6. Output Files

Initial geographic classification:

- `data/processed/fuel/nainital_fuel_classes_2021.tif`
- `results/fuel_class_statistics.csv`

Configuration:

- `configs/fuel_classes.yaml`

Implementation:

- `scripts/fuel_classification.py`

## 7. Validation

The initial execution completed successfully.

Verified:

- YAML configuration loaded successfully.
- All 11 WorldCover mappings were recognized.
- All 53,363,936 valid input pixels were classified.
- No unmapped input classes were reported.
- Output raster dimensions: 13,510 × 7,602.
- Output raster type: Byte.
- NoData value: 0.
- Raster compression: DEFLATE.
- CSV statistics were successfully exported.
- Pixel counts across fuel categories equal the valid input pixel count.

## 8. Important Technical Limitation

The initial fuel raster retains the geographic CRS EPSG:4326.

A projected version using WGS 84 / UTM zone 44N (EPSG:32644) is required for the metric-based wildfire simulation.

The projected fuel raster is therefore a separate validation task and must not be confused with the initial geographic output.

## 9. Modelling Limitations

- Fuel categories are simplified representations of land cover.
- Spread coefficients are preliminary assumptions.
- Fuel moisture, biomass, seasonal variation and vegetation density are not yet represented.
- Built-up areas are treated as non-burnable in the initial model.
- Snow and water share a simplified non-burnable category.

These limitations will be addressed through subsequent environmental data integration and model calibration.

## 10. Next Implementation Stage

1. Generate the projected fuel classification raster in EPSG:32644.
2. Validate raster dimensions, resolution and CRS.
3. Integrate elevation data.
4. Integrate historical fire observations.
5. Develop the initial C++ wildfire propagation model.
6. Compare sequential and OpenMP execution.

**Conclusion:** The initial land-cover-to-fuel classification pipeline is operational. Its geographic output and statistics have been validated. The projected metric raster remains to be validated before simulation integration.

## 11. Subsequent geographical integration - 2026-12-24

The aligned projected fuel raster has since
been validated and integrated into the C++
geographical initialization component.

All ten fuel-class counts match the
simulation grid contract.

Included fuel codes 6 and 7 are non-burnable.

Other recognized included fuel categories
are initialized as Unburned.

Excluded domain cells take precedence.

Fuel coefficients remain provisional and
are not yet used by the spread algorithm.

See [Geographical Integration](GEOGRAPHICAL_INTEGRATION.md).
