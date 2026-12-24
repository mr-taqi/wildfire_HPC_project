# Simulation Grid Contract

Date: 2026-12-16
Study area: Nainital district, Uttarakhand, India
Status: Raster input validation passed

## 1. Purpose

Define the interface between geospatial preprocessing
and the sequential C++ wildfire simulation engine.

## 2. Input rasters

- data/processed/fuel/nainital_fuel_classes_aligned_utm44n.tif
- data/processed/elevation/nainital_dem_utm44n.tif
- data/processed/elevation/nainital_slope.tif
- data/processed/elevation/nainital_aspect.tif

All four rasters have matching dimensions, CRS and
affine transformations.

## 3. Grid specification

- CRS: EPSG:32644
- Rows: 2456
- Columns: 3782
- Total cells: 9288592
- Resolution: approximately 28.84 metres
- Fuel NoData: 0
- Terrain NoData: -9999
- Elevation units: metres
- Slope units: degrees
- Aspect units: degrees

## 4. Input validation results

| Raster | Valid cells | Invalid cells |
| --- | ---: | ---: |
| Fuel | 4795344 | 4493248 |
| DEM | 4795276 | 4493316 |
| Slope | 4775972 | 4512620 |
| Aspect | 4761537 | 4527055 |

- Unknown fuel codes: 0
- Invalid slope values: 0
- Invalid aspect values: 0
- All four rasters valid: 4761537
- All four rasters invalid: 4491266
- Inconsistent validity: 35789

## 5. Common simulation-domain rule

A cell belongs to the valid simulation domain if:

    valid_fuel AND valid_dem AND valid_slope
    AND (valid_aspect OR zero_slope)

Fuel codes must be recognized by
configs/fuel_classes.yaml.

Flat terrain has no meaningful aspect direction.
Missing aspect is permitted only when slope is
exactly zero.

No missing elevation, slope or fuel values are
interpolated or invented.

## 6. Final simulation domain

- Valid cells: 4775972
- Excluded cells: 4512620
- Domain coverage: 51.4176%
- Flat cells preserved: 14435
- Remaining inconsistent cells excluded: 21354
- Burnable cells: 4703126
- Non-burnable cells: 72846

## 7. Fuel distribution

| Code | Fuel class | Valid domain cells |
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

## 8. Generated domain mask

Path:
data/processed/simulation/nainital_simulation_domain_mask.tif

Data type: unsigned 8-bit integer.

- 0: excluded from the valid simulation domain
- 1: included in the valid simulation domain

Both values are meaningful. The mask does not
assign a NoData value.

The generated mask was reopened and verified
against the computed domain array.

## 9. Simulation implementation requirements

- Excluded cells must not participate in fire spread.
- Domain validity and fuel burnability are separate.
- Valid non-burnable cells must remain distinguishable
  from excluded cells.
- Undefined aspect on flat terrain must not be used
  as a physical direction.
- Aspect-dependent terrain effects must be neutral
  for flat cells.
- Original input rasters remain unchanged.
- Fuel parameters remain provisional until calibration.

## 10. Reproducibility

Run from the project root:

    python scripts/validate_simulation_inputs.py

Verified environment:

- Python 3.15.3
- GDAL 3.13.3
- NumPy 2.5.5
- PyYAML 6.0.4

Result: VALIDATION PASSED

## 11. Limitations

This validation establishes spatial alignment,
recognized input values and simulation-domain
consistency. It does not establish predictive
accuracy or operational wildfire forecast reliability.

The excluded inconsistent cells have not been
reconstructed. Their potential effect on simulated
fire propagation should be considered during
model validation.

The domain rule is a preprocessing design decision
subject to mentor review.

## 12. C++ integration validation - 2026-12-24

Full Nainital geographical initialization
passed in Debug and Release.

All grid dimensions, domain counts and ten
fuel-class counts match this contract.

Each configuration performed 27865776
state-buffer and arrival-record comparisons.

Observed mismatches: zero.

Terrain rasters are not yet loaded into
the C++ environmental model.

See [Experiment 002](EXPERIMENT_002.md).
