# Experiment 019 — Historical weather ensemble

Development parent: `6b9a1b309e95d56600bdc1f9725609ee0399a29c`.

Nine equally weighted deterministic weather perturbations, using the same historical Nainital grid, ERA5 inputs, ignition cells, baseline spread parameters and 60 updates of 30 s. The high reference-rate case is not part of this weather-only ensemble.

| Scenario | Wind multiplier | Clockwise offset (deg) | RH offset (pp) | Reached cells | Projected area (km²) | Change (%) |
|---|---:|---:|---:|---:|---:|---:|
| baseline | 1 | 0 | 0 | 26880 | 22.3608 | +0.00 |
| lower_wind | 0.75 | 0 | 0 | 24414 | 20.3094 | -9.17 |
| elevated_wind | 1.25 | 0 | 0 | 30159 | 25.0886 | +12.20 |
| stronger_wind | 1.5 | 0 | 0 | 34230 | 28.4751 | +27.34 |
| clockwise_wind | 1 | 30 | 0 | 27291 | 22.7027 | +1.53 |
| anticlockwise_wind | 1 | -30 | 0 | 29265 | 24.3449 | +8.87 |
| dry | 1 | 0 | -10 | 30768 | 25.5952 | +14.46 |
| humid | 1 | 0 | 10 | 23476 | 19.5291 | -12.66 |
| combined | 1.5 | 0 | -10 | 39008 | 32.4498 | +45.12 |

Union reached cells: 47176. Reached by all nine: 16011.

## Mathematics and encodings

For cell i, count C_i is the sum of reached indicators across K=9 scenarios; reach fraction is C_i/K. Arrival indices are converted to seconds by multiplying by 30. Earliest arrival is the minimum over reaching scenarios. Conditional mean is the sum of their arrival seconds divided by C_i. Population SD is sqrt(sum(t²)/C_i − mean²), independently checked using squared residuals. A single reaching scenario has conditional SD zero, which does not imply low uncertainty. Initial ignitions have zero arrival. Unreached eligible cells have count/fraction zero and arrival NoData. Excluded and non-burnable cells have NoData for all five products (255 for count, −9999 for floating maps).

## Validation and limitations

Synthetic aggregation and GeoTIFF round-trip passed. Baseline and dry outputs match Experiment 018 exactly. Every scenario was checked against original geographical state/arrival encodings; all five output rasters were read back and checked against raw arrays. Count conservation, overlap conservation, arrival comparison and cumulative progression passed.

These are selected-scenario reach fractions conditional on the specified ignitions and 30-minute horizon, not calibrated wildfire probabilities. Conditional arrival summaries exclude scenarios that do not reach a cell; they are not unconditional forecasts. The effective humidity adjustment does not reconstruct thermodynamic weather. Pixel-count area is projected area, not observed burned area. Sequential only; formal ensemble scaling, asset exposure, operational forecasting and independent physical calibration remain outside this experiment.

Evidence: `evidence/step-08a43/`. Full arrays and georeferenced maps: `results/geospatial/step-08a43/` (local ignored storage).
