# Experiment 013 — Full-domain configurable scenario sensitivity

## Scope and provenance

Step 08A.1 introduced eight explicit spread parameters into the portable sequential C++ executable. Step 08A.2 evaluated them on the Nainital grid on 2027-01-02 (AppleClang 21.0.0, Apple arm64). The historical weather interval starts at epoch 1714122000 (2024-04-26 14:30 IST), duration 1800 s, timestep 30 s, 60 updates. There are 2,456 rows, 3,782 columns, 9,288,592 total cells, 4,775,972 valid domain cells, 72,846 non-burnable and 157 historical ignition cells. The original inputs and outputs are not modified.

The initial incremental build retained an old CLI; an independent fresh candidate build resolved this. All 13 CTest tests and separate synthetic CLI regression passed. The original, implicit-default and explicit-default historical state and arrival arrays match the protected Experiment 011 hashes exactly. See the original recovery log and report in `evidence/step-08a2/`.

## Controlled experiment

Only the reference spread rate changes from 0.10 to 0.20 m/s. Other coefficients, weather, ignition, barriers and time discretization remain fixed. For an eligible edge the existing experimental model combines the reference rate and fuel, wind, slope and humidity factors, capped by the maximum spread rate. This experiment does not modify the propagation equations.

| Model time (s) | Baseline reached | Higher-rate reached |
|---:|---:|---:|
| 0 | 157 | 157 |
| 300 | 1702 | 4351 |
| 600 | 5277 | 12968 |
| 900 | 9893 | 23563 |
| 1200 | 15055 | 36126 |
| 1500 | 20636 | 50398 |
| 1800 | 26880 | 66243 |

Pixel area = 831.8762352909858 m². Projected reached area = reached cells × pixel area / 1,000,000. Baseline = 22.3608332046217 km²; higher rate = 55.10597745438078 km². Difference = 32.74514424975908 km². Ratio = 66243 / 26880 = 2.4643973; relative increase = 146.4397%. This is an observed sensitivity, not a universal scaling law.

## Spatial and temporal comparisons

Intersection = 26,880; baseline-only = 0; higher-rate-only = 39,363; union = 66,243. Jaccard similarity = intersection / union = 0.4057787. Neither reached = 9,222,349 across the entire computational rectangle (includes excluded and non-burnable cells); 4,636,883 are valid burnable cells unreached by either scenario.

For the common reached cells, arrival difference = alternative arrival timestep minus baseline arrival timestep, multiplied by 30 seconds. There are 26,649 earlier (99.140625%), 231 equal (including initial ignitions), and zero later. These are conditional on common reach; no arrival time is imputed for unreached cells.

## Execution timing and limitations

Single observed propagation durations in seconds: original 7.940587, implicit 7.907361, explicit 7.893099, high 7.994511. These are not repeated HPC benchmarks, speedup measurements or evidence of statistical significance. MPI/OpenMP/CUDA scenario integration remains pending. The model is experimental and uncalibrated; these areas are modelled reach, not observed burned area or validated forecasts.

## Reproducibility

The original evidence ZIP is retained externally; its 16 members are archived byte-for-byte in `evidence/step-08a2/`. The raw binary arrays remain external and are identified by SHA-256 in `report.json`. The `scripts/step08a2_historical.py` utility is retained as the exact historical experiment driver; it intentionally references the pre-commit checkpoint and local build paths, so rerunning after this commit requires adapting those paths/checkpoint in a separate copy or using the original snapshot. The original evidence manifest is relative to its directory; COMMIT_SHA256SUMS uses repository-root paths. No original source or data is normalized for archival.
