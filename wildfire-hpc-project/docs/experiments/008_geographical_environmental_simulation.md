# Experiment 008 — Full geographical environmental wildfire simulation

Date: 27 December 2026. Status: completed; preserved as sequential baseline `v0.2.0-sequential-environmental`. Model calibration: **experimental**.

## 1. Objective and scope

Integrate real geographical terrain, fuel classification, historical fire observations and atmospheric conditions with the sequential physical propagation engine from Experiments 006–007. Establish a reproducible sequential reference for subsequent OpenMP and MPI work. This is an engineering and numerical sensitivity experiment, not validation against observed fire perimeters or operational arrival times.

## 2. Configuration

| Parameter | Value |
|---|---|
| Study region | Nainital, Uttarakhand, India |
| Historical interval | 26 April 2024, 14:30–15:00 IST (09:00–09:30 UTC) |
| Start/end Unix seconds | 1714122000 / 1714123800 |
| Physical duration | 1800 s |
| CRS | EPSG:32644 |
| Rows × columns | 2456 × 3782 |
| Rectangular cells | 9,288,592 |
| Valid domain | 4,775,972 |
| Burnable / non-burnable / excluded | 4,703,126 / 72,846 / 4,512,620 |
| Initial historical ignition cells | 157 |
| Pixel width / height | 28.84150982418994 / 28.84301967413907 m |
| Projected pixel area | 831.8762352909858 m² |
| Timesteps | 30, 15, 10 s |
| Execution | Sequential C++ Release, Apple M1, 8 GiB |
| Spread parameters | Experimental defaults, unchanged between runs |

Historical FIRMS detections are representative seed cells, not exact fire perimeters. All 157 are initialized simultaneously at model time zero. See earlier [historical fire integration](003_historical_fire_integration.md), [weather integration](005_historical_weather_integration.md), [spread rates](006_environmental_spread_rates.md) and [physical propagation](007_physical_environmental_propagation.md).

## 3. Implementation and traceability

| Component | Implementation | Responsibility |
|---|---|---|
| Raster input | `include/GeoRaster.hpp`, `src/GeoRaster.cpp` | Byte and signed Int16 reading; GDAL alignment validation |
| Geographical environment | `include/GeoInitialization.hpp`, `src/GeoInitialization.cpp` | FireState, environmental vector, physical pixel dimensions |
| Historical ignition | `HistoricalIgnition` | Existing seed loader and initialization |
| Weather | `WeatherData` | Existing immutable native snapshots and on-demand local sampling |
| Physical computation | `EnvironmentalSpread`, `EnvironmentalRunner`, `FireState` | Existing directional rate, independent incoming-edge progress, synchronous updates, persistent arrival records |
| Driver | `src/environmental_sim_main.cpp` | Input checks, timestamps, propagation, consistency audits, optional export |
| Output | `include/GeoOutput.hpp`, `src/GeoOutput.cpp` | GeoTIFFs, physical time metadata, exact read-back |
| Analysis | `scripts/visualize_environmental_simulation.py`, `scripts/analyze_timestep_sensitivity.py` | Numerical raster consistency, maps, CSVs, timestep comparisons |

`wildfire_core` remains independent of GDAL; `wildfire_geo` provides geographical input/output. The deterministic reference simulator is preserved. The new geographical driver is `wildfire_environmental_sim`.

## 4. Elevation reader and full-grid validation

Signed Int16 elevation preserves negative elevations and distinguishes NoData through metadata. The DEM NoData value is -9999. The new initializer rejects missing burnable elevations, inconsistent storage, alignment errors and non-north-up/non-metric grids. Excluded cells use neutral environmental values; missing non-burnable elevation is neutralized.

The full-grid validator examined 9,288,592 cells. Burnable elevation range: 210–2632 m; missing burnable and valid-domain elevations: zero. DEM numerical storage: 18,577,184 bytes. Aggregate statistics matched the earlier Python reference. This is not a pixel-by-pixel Python–C++ elevation-array comparison.

## 5. Full geographical environmental initialization

The initializer reuses existing geographical state classification and constructs the row-major environmental vector. Full-grid verification evaluated five properties per cell (current state, next buffer, arrival sentinel, fuel, elevation), plus eight incoming-edge progress slots per cell.

- 46,442,960 cell property comparisons.
- 74,308,736 edge progress comparisons.
- 120,751,696 total property comparisons, zero mismatches.
- EnvironmentalCell: 16 bytes; vector payload: 148,617,472 bytes.
- Directed progress payload: 594,469,888 bytes.
- Runner construction completed; initial elapsed time and every edge progress value were zero.

## 6. Historical weather validation

The original binary and reference CSV passed SHA-256 checks. The reference validator repeated 9,891 comparisons over 1,099 records (157 locations, seven timestamps), zero mismatches, maximum discrepancy 5.258016244625e-13 (across fields of different units).

The mapping matches all 4,775,972 valid cells, including the 157 initial ignition locations. The full-domain test evaluated 61 timestamp boundaries at 30-second spacing, 291,334,292 local samples and 2,622,008,628 field finiteness checks.

| Quantity | Minimum | Maximum |
|---|---:|---:|
| Relative humidity (%) | 14.249705758 | 23.756936520 |
| Wind speed (m/s) | 3.335975727 | 6.182916164 |
| Temperature (°C) | 29.962125427 | 39.402630007 |

Nonfinite fields, out-of-range humidity and wind magnitude tolerance failures: zero. Maximum wind rotation magnitude discrepancy: 0.000000184 m/s. Sampling interfaces agreed and repeated queries at initial ignition locations were deterministic. Full-domain sampling and checks took 5.745520417 s; total process 6.63 s.

These are numerical admissibility and mapping checks, not independent atmospheric observations. No humidity clipping was introduced.

## 7. Physical integration

For update k (one-based), sample weather at start + (k − 1)Δt, then execute a synchronous update ending at elapsed kΔt. Existing target-centred fuel/weather evaluation, terrain gradient, directional wind eligibility, diagonal corner restrictions and edge accumulation remain unchanged.

The first 30-second update reached 18 additional cells (157 → 175) in 0.140048 s. The full run reproduced the first checkpoint.

## 8. Full historical run (30 s)

| State | Initial | Final |
|---|---:|---:|
| Unburned | 4,702,969 | 4,676,246 |
| Reached/burning | 157 | 26,880 |
| Non-burnable | 72,846 | 72,846 |
| Excluded | 4,512,620 | 4,512,620 |

Completed 60 updates and 1800 simulated seconds. Newly reached: 26,723. All original seeds retained arrival zero. State accounting, barrier preservation, arrival validity, original seed persistence, cumulative ignition accounting and elapsed time checks passed.

| Elapsed minutes | Reached cells |
|---:|---:|
| 0 | 157 |
| 0.5 | 175 |
| 5 | 1,702 |
| 10 | 5,277 |
| 15 | 9,893 |
| 20 | 15,055 |
| 25 | 20,636 |
| 30 | 26,880 |

Propagation without export: 7.944268 s; end-to-end: 8.82 s. Modelled final projected reached-cell area: 22.3608332046217 km² (not measured historical burned area).

## 9. Geographical output

| Output | Type | Semantics |
|---|---|---|
| `fire_state.tif` | UInt8 | 0 unburned, 1 reached/burning, 2 burned, 3 non-burnable, 4 excluded |
| `arrival_time.tif` | Int32 | Computational first-arrival step |
| `arrival_seconds.tif` | Float64 | Physical first-arrival elapsed seconds |
| `initial_ignitions.tif` | UInt8 | Initial seed mask |

Arrival sentinels: -4 unknown, -3 unreached, -2 non-burnable, -1 excluded. Negative sentinels remain categorical, not elapsed seconds. Time-zero means initial seed. GeoTIFFs preserve CRS and transform, use LZW tiled output and experimental calibration metadata for physical outputs. Export is optional and timed separately.

Four files × 9,288,592 pixels = 37,154,368 read-back comparisons per configuration. All three configurations: 111,463,104 comparisons, zero mismatches. All twelve output checksums were verified. No-export and export-enabled 30-second runs reproduced the reported growth checkpoints; full-array repeatability between separate runs remains to be demonstrated.

## 10. Scientific visualization

Raw numerical rasters are not RGB images. Python validates alignment, categorical state/arrival consistency, physical conversion and initial ignition relationships, then creates scientific maps with colour scales.

### District overview
![District arrival map](008_evidence/figures/02_district_arrival_time.png)

### Detailed local map
![Local fire cluster](008_evidence/figures/03_detailed_fire_cluster.png)

The fixed local window is rows [640,896), columns [1664,1920): 65,536 cells, 3,882 reached after 30 minutes. Selected by maximizing reached count among overlapping 256-cell windows with stride 128. This is a visualization choice, not hazard ranking.

### Temporal progression
![Local temporal progression](008_evidence/figures/04_temporal_progression.png)

### Final fire state
![Final fire state](008_evidence/figures/01_final_fire_state.png)

### District-wide quantitative growth
![Growth analysis](008_evidence/figures/05_fire_growth_analysis.png)

Arrival colour denotes time, not intensity or severity. Terrain colour denotes elevation; adding an explicit terrain legend, north arrow and location labels would improve interpretation. The original visualization CSV records seed count as an initial increment; the corrected archived CSV separates initial seeds and propagated cells.

## 11. Numerical timestep sensitivity

Inputs, parameters and physical duration were held constant; timestep and therefore update count and weather evaluation times changed.

| Metric | 30 s | 15 s | 10 s |
|---|---:|---:|---:|
| Updates | 60 | 120 | 180 |
| Reached cells | 26880 | 28744 | 29449 |
| Newly reached | 26723 | 28587 | 29292 |
| Projected area (km²) | 22.360833 | 23.911451 | 24.497923 |
| Propagation (s) | 7.948324 | 15.968093 | 24.098947 |
| Wall incl. export (s) | 9.66 | 17.62 | 25.35 |
| Export (s) | 0.686465 | 0.764822 | 0.652384 |

![Growth sensitivity](008_evidence/figures/01_growth_sensitivity.png)

![Computational cost](008_evidence/figures/02_computational_cost.png)

Aggregate extent grows under refinement in this experiment. Relative count changes are +6.93% (30→15), +2.45% (15→10), and +9.56% (30→10). This is not proof of numerical convergence.

## 12. Spatial agreement

| Pair (s) | Intersection | Union | First only | Second only | IoU |
|---|---:|---:|---:|---:|---:|
| 30 vs 15 | 26880 | 28744 | 0 | 1864 | 0.935151684 |
| 30 vs 10 | 26880 | 29449 | 0 | 2569 | 0.912764440 |
| 15 vs 10 | 28737 | 29456 | 7 | 712 | 0.975590712 |

Both finer reached sets contain the final 30-second reached set. The 15-second set is not strictly contained within the 10-second set.

![Spatial agreement](008_evidence/figures/03_spatial_agreement.png)

The maps show a fixed local window; the reported IoU is district-wide.

## 13. Arrival-time discrepancies

Computed only on cells reached by both runs, excluding the 157 identical time-zero seeds. Signed difference = first minus second arrival seconds.

| Pair (s) | MAE (s) | RMSE (s) | Max abs (s) | Signed mean (s) |
|---|---:|---:|---:|---:|
| 30 vs 15 | 56.835872 | 68.106133 | 255 | 56.823523 |
| 30 vs 10 | 75.717547 | 88.891311 | 310 | 75.706320 |
| 15 vs 10 | 20.963086 | 26.788656 | 105 | 19.829076 |

![Arrival discrepancies](008_evidence/figures/04_arrival_distributions.png)

A 15-second timestep is a provisional balanced development configuration: IoU 97.559% relative to 10 s and approximately 21 s MAE, with about 33.74% lower observed propagation runtime. Retain all three timesteps for controlled comparisons. The finer numerical run is not historical ground truth. Local discrepancies may be important for later asset arrival analysis.

## 14. Computational performance

See [Benchmarks](../BENCHMARKS.md), including exact instrumented timings, memory observations and the proposed repeated-run protocol. Current results are individual development executions, not formal HPC speedup measurements. The full grid is traversed per update; on this fixed workload runtime scales approximately with update count. Timing boundaries distinguish setup, snapshot creation, physical propagation, audit, export and full process.

## 15. Reproduction

From the project directory, configure/build the optional GDAL-enabled Release target:

```sh
cmake -S . -B build/geo-release -DCMAKE_BUILD_TYPE=Release -DWILDFIRE_ENABLE_GDAL=ON -DBUILD_TESTING=ON
cmake --build build/geo-release -j 4
ctest --test-dir build/geo-release --output-on-failure
```

For standard GDAL-independent regression, use a separate Release build with `-DWILDFIRE_ENABLE_GDAL=OFF`.

Install the recorded direct visualization dependencies in a compatible Python environment using `python -m pip install -r requirements-visualization.txt`. This is a version record, not a full cross-platform lockfile.

Verify the inputs against the input manifest. Example command for a fresh output directory:

```sh
build/geo-release/wildfire_environmental_sim \
  data/processed/fuel/nainital_fuel_classes_aligned_utm44n.tif \
  data/processed/simulation/nainital_simulation_domain_mask.tif \
  data/processed/elevation/nainital_dem_utm44n.tif \
  data/processed/era5/cpp_input/nainital_weather_v1.bin \
  data/processed/firms/nainital_initial_ignitions.csv \
  1714122000 1800 30 \
  data/processed/simulation/experiment_008_reproduction_dt30
```

Change 30 to 15 or 10 and choose a distinct nonexistent destination. Omit the output argument for propagation-only timing.

In a separate fresh reproduction workspace, use directory names `experiment_008_dt30`, `experiment_008_dt15`, `experiment_008_dt10` to run the existing analysis scripts:

```sh
python scripts/visualize_environmental_simulation.py
python scripts/analyze_timestep_sensitivity.py
```

Do not overwrite existing validated outputs. The scripts currently assume fixed directory names and known baseline counts. The sensitivity script embeds the original measured runtimes: newly generated runtime charts are historical records unless that performance input is explicitly updated. Do not present them as new timings. GeoTIFF file hashes may differ across GDAL versions even when pixel arrays and metadata agree.

## 16. Evidence and provenance

The original evidence archive contains nine PNGs, six CSVs, two original sensitivity logs and five JSON manifests (22 files). Earlier performance observations are transcribed from terminal output; original logs for those runs are not all available. The environment was captured after the runs. The source manifest identifies the twelve selected implementation files before commit, not the entire repository.

- [Original performance observations](008_evidence/tables/development_performance.csv)
- [Detailed phase timings](../benchmarks/experiment_008_phase_timings.csv)
- [Simulation summary](008_evidence/tables/simulation_summary.csv)
- [Pairwise metrics](008_evidence/tables/pairwise_comparison.csv)
- [Growth comparison](008_evidence/tables/growth_comparison.csv)
- [Corrected growth](008_evidence/tables/fire_growth_corrected.csv)
- [Original 15-second log](008_evidence/logs/dt15.log)
- [Original 10-second log](008_evidence/logs/dt10.log)
- [Inputs](008_evidence/provenance/input_manifest.json)
- [Output hashes](008_evidence/provenance/output_checksums.json)
- [Source hashes](008_evidence/provenance/source_checksums.json)
- [Environment](008_evidence/provenance/environment.json)
- [Evidence hashes](008_evidence/provenance/evidence_checksums.json)

## 17. Mathematical traceability

[Mathematical Foundations](../MATHEMATICAL_FOUNDATIONS.md), Sections 38–54, records this phase's mathematical definitions, units, project examples, limitations and implementation links. Earlier Sections 1–37 retain the underlying environmental spread, weather and computational mathematics.

## 18. Limitations and future validation

- Experimental spread coefficients and persistent-burning simplification.
- Historical active-fire detections are representative seeds, not simultaneous observed ignition times.
- Relative humidity is not measured fuel moisture; interpolated ERA5 is not fine-resolution observation.
- Projected reached-cell extent is not observed burned area, severity or terrain surface area.
- Numerical convergence, independent full geographical propagation verification, repeated-run full-array equivalence and historical predictive calibration are not established.
- Visualization configuration is fixed and performance inputs in sensitivity analysis are historical.
- Formal repeated performance benchmarking, OpenMP/MPI, PARAM scaling and operational asset exposure remain future work.

## 19. Conclusion

Experiment 008 establishes a functioning sequential geographical environmental simulation and numerical comparison workflow. The next engineering milestone is OpenMP, with output equivalence against the preserved sequential baseline. This does not certify real-world forecasting or evacuation guidance.
