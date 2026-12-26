# Initial Methodology and Modeling Assumptions

## Data preparation
1. Obtain and archive the AOI boundary and source datasets.
2. Inspect metadata, temporal coverage, nodata, CRS, and spatial coverage.
3. Select a model grid resolution appropriate to the coarsest influential inputs and computational budget. Do not assume that resampling ERA5 to 10 m creates 10 m weather information.
4. Reproject to a suitable local metric CRS for distance, slope, and cell-neighbour calculations.
5. Clip all layers to the AOI plus a buffer to reduce edge artefacts.
6. Derive slope/aspect from the DEM and map land-cover categories to documented fuel-proxy classes.
7. Align rasters to one grid and preserve a data-preparation manifest.

## Spread model
- Begin with a deterministic baseline and a clearly defined neighbourhood.
- Use double buffering: read only the current timestep and write ignitions/state changes to a separate next timestep. Never update the active grid in place.
- Add directional influence from wind speed/direction and upslope/down-slope terrain effects.
- Use fuel/land-cover classes to modulate spread potential; non-fuel classes act as barriers or low-probability cells according to explicit rules.
- Consider probabilistic spread only after the deterministic model is tested.
- Track burned/active/unburned states and elapsed simulation time explicitly.

## Parallelization
- Keep the sequential implementation as the correctness reference.
- OpenMP: parallelize independent cell updates with race-free read-current/write-next semantics.
- MPI: partition the grid into subdomains with halo/ghost-cell exchange at each timestep.
- CUDA: implement only after GPU allocation and compiler/runtime access are confirmed.
- Benchmark identical inputs, parameters, and stopping conditions; report runtime, speedup, efficiency, and correctness differences.

## Validation and interpretation
- Compare simulated ignition/spread patterns with selected historical events where temporal and spatial data permit.
- Treat FIRMS detections as sampled observations with overpass and detection limitations, not exact fire-front truth.
- Perform sensitivity tests for wind, fuel mapping, cell size, and spread coefficients.
- Arrival time and exposure outputs are conditional scenario estimates. Document uncertainty and avoid presenting them as official warnings.

## Historical initialization methodology - Experiment 003

Use GDAL and explicit traditional GIS axis ordering
to transform FIRMS longitude and latitude into UTM
zone 44N coordinates.

Use the inverse raster affine transformation and
flooring to determine zero-based row and column.

Retain nominal and high-confidence presumed vegetation
fire observations within the valid simulation domain
and burnable fuel classes.

Use an inclusive start and exclusive end timestamp.
Consolidate detections mapped to identical cells.

Experiment 003 uses the 26 April 2024 07:00-09:00 UTC
observation window and initializes 157 unique cells.

Later observations are excluded from initialization.

The current deterministic model retains all burning
cells in the Burning state. BFS arrival distances
provide an independent correctness reference.

No physical timestep duration or real-world fire
arrival prediction is established by this experiment.

## Geographical output methodology - Experiment 004

Export cell states as unsigned Byte and arrival
records as signed Int32 GeoTIFF rasters.

Preserve the input raster affine transform and CRS.

Preserve all explicit simulation state codes and
arrival sentinels without assigning NoData.

Use lossless LZW compression and tiled raster storage.

Reopen every output and compare its complete pixel
array against the original in-memory simulation.

Independently validate geographical outputs using
Python, GDAL and NumPy.

Reconstruct cumulative propagation at timestep t
using cells whose arrival records satisfy:

0 <= arrival <= t

Generate scientific figures with terrain hillshade,
discrete arrival colours, scale bars and coordinates.

Terrain visualization does not modify propagation
physics or establish physical spread rates.

## Weather methodology - Experiment 005

Acquire hourly ERA5 single-level reanalysis over
a buffered geographical extent.

Validate timestamps, axes, variable units, finite
values and source provenance.

Use bilinear spatial and linear temporal
interpolation without extrapolation.

Transform simulation cell centres from projected
UTM to geographical coordinates.

Precompute interpolation fractions and projected
wind rotation for each valid domain cell.

Calculate derived meteorological quantities after
interpolation of original weather components.

Compare the C++ implementation against controlled
fixtures and the Python historical reference.

Weather interpolation is numerical estimation,
not fine-resolution observational downscaling.

## Environmental propagation methodology

The experimental directional rate uses fuel, wind projection,
elevation gradient and atmospheric humidity factors.

Cardinal spread is allowed between valid burnable cells.
Diagonal spread requires wind eligibility and clear corners.

Physical travel progress is accumulated independently for
each incoming edge.

The simulation preserves synchronous updates and records
first arrival at timestep boundaries.

Parameters remain experimental and require calibration.

See [Mathematical Foundations](MATHEMATICAL_FOUNDATIONS.md).

## Integrated historical environmental methodology — Experiment 008 (27 December 2026)

Validate fuel, domain and signed elevation rasters for alignment and projected north-up metre geometry. Initialize geographical fire states, then historical FIRMS representative seed cells. Load the existing compact ERA5 weather binary and verify mapping membership. At the beginning of each computational interval prepare an immutable native weather snapshot. Sample receiving-cell weather on demand using the existing spatial interpolation and projected wind transformation.

Compute directional rate from fuel, terrain gradient, projected wind and relative humidity. Accumulate independent eligible incoming-edge distances. Apply synchronous boundary ignition and preserve first arrival. The model retains persistent burning. Physical duration and integer timestep are independently configurable, with exact divisibility required.

Experiment 008 uses 1800 physical seconds and 30-, 15-, 10-second timesteps. Compare reached populations, projected area, spatial intersection/union, IoU, common propagated-cell MAE/RMSE/max/signed discrepancy, computational time and memory. Separate initial seeds from propagated cells. A 15-second timestep is a provisional balanced configuration, not a proven converged or scientifically calibrated resolution.

Export physical seconds alongside computational arrival steps, preserving negative sentinels. Python visualization and analysis operate on numerical output without altering it. Distinguish time colours from intensity and terrain colours from fuel classes. Scientific predictive calibration and operational suitability remain pending.

See [Experiment 008](experiments/008_geographical_environmental_simulation.md) and [Mathematical Foundations](MATHEMATICAL_FOUNDATIONS.md).
