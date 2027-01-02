# Experiment 018 — Sequential weather integration

Date: 2027-01-02. Parent: `177a55ca837d99b82b9ce2bec5becbfc3c37d487`.

The portable sequential executable accepts `--weather-perturbation FILE` alongside
the existing `--scenario FILE` option, in either order. Legacy positional calls remain
supported. Explicit perturbations are intentionally rejected in OpenMP mode until
parallel integration is validated. The PARAM build script adds the shared dependency;
shell syntax is checked, but PARAM compilation is pending.

The existing historical inputs, interpolation, propagation and output encodings
are unchanged. Step 08A.4.1 is documented in `017_weather_perturbation.md`.

## Controlled historical experiment

Nainital, start epoch 1714122000 (2024-04-26 09:00 UTC), 1,800 s duration,
30 s timestep, 60 updates, 9,288,592 cells, 157 initial ignitions.

| Case | Reached cells | Reached area (approx. km²) | Original propagation time (s) |
|---|---:|---:|---:|
| Implicit baseline | 26,880 | 22.36 | 8.000266 |
| Explicit identity | 26,880 | 22.36 | 7.988950 |
| High reference rate, identity weather | 66,243 | 55.11 | 8.024968 |
| Dry, RH offset -10 percentage points | 30,768 | 25.60 | 7.998839 |

Dry versus baseline: +3,888 reached cells (+14.4643%) and approximately
+3.23 km² net reached area using 831.8762352909858 m² per cell.
This is net count/area change, not a spatial difference footprint or an
observed real-fire burned area. Wind, spread parameters and other inputs
are unchanged for that comparison.

## Revalidation and provenance

The initial Release CTest suite passed 12/12; both CLI suites passed.
A literal backslash-n in the weather configuration log was corrected to an actual
newline, with no changes to numerical computation. The corrected Release suite
passed 12/12, both CLI suites passed again, and all four full historical runs
reproduced the original state and arrival SHA-256 hashes (74,308,736 cell values
represented across eight matching arrays). The corrected log format was verified.
The initial identity pair was byte-identical, and the prior high-rate reference
was preserved. Original and corrected evidence are in `evidence/step-08a42/`.
The original raw arrays are retained locally in `results/geospatial/step-08a42/`.

## Limitations

These are controlled sensitivity results, not calibrated predictions or formal
performance benchmarks. Effective RH adjustment is not a thermodynamically
reconstructed weather forecast. Spatial overlap, conditional arrival statistics,
ensemble aggregation, infrastructure exposure and parallel weather integration
require separate validation. No operational warning is claimed.
