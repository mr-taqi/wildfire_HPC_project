# Experiment 017 — Configurable weather perturbations

## Step 08A.4.1 — Foundation (validation pending on project host)

Base development commit: `d98cdb15ff625ebdfc2711f2f47c59770ffd06ee`.
Protected master and tag `v0.5.0-cuda-environmental`:
`6bec938c7014df1b9c9da4d415f04c8b48371be2`.

This step adds a GDAL-independent transformation of an already sampled
`LocalWeather`. It does not connect the module to any simulation executable,
change the original weather binary, or modify any propagation implementation.

## Configuration contract

All three keys are required in explicit files; comments and whitespace are
allowed. Unknown, duplicate, missing, malformed and nonfinite values are errors.

| Key | Identity | Accepted range |
| --- | --- | --- |
| wind_speed_multiplier | 1 | finite, nonnegative |
| wind_direction_offset_deg | 0 | [-180, 180] degrees |
| relative_humidity_offset_pp | 0 | [-100, 100] percentage points |

These bounds are software design choices, not calibrated uncertainty ranges.

## Mathematics

For each wind pair (east, north), independently in geographic and projected
grid frames, let m be the multiplier and theta the clockwise rotation in radians.

    east'  = m * (east*cos(theta) + north*sin(theta))
    north' = m * (-east*sin(theta) + north*cos(theta))
    wind_speed' = hypot(u10', v10')
    RH' = clamp(RH + offset, 0, 100)

The existing geographic-to-grid transformation is itself a rotation using
stored per-cell coefficients, so applying the same rotation in both frames
preserves their relationship up to floating-point rounding and existing
coefficient precision. Recompute speed from geographic components, as in
WeatherData. Exact cardinal rotations avoid tiny trigonometric residuals.
Zero scale yields calm wind. Identity returns the original sample directly.
Humidity-only scenarios preserve every wind field exactly; wind-only scenarios
preserve humidity exactly. Temperature and dew point remain unchanged.
Humidity offsets represent effective model inputs, not a thermodynamically
reconstructed atmosphere. A nonzero humidity offset rejects invalid original
humidity rather than silently correcting it. Wind transformations reject
nonfinite original components and overflow.

Example: geographic wind (3,4) m/s, scale 1.25 and clockwise 30 degrees
produces approximately (5.747595, 2.455127) m/s, speed 6.25 m/s.
60% humidity with -10 pp becomes 50%. This is a synthetic test example.

## Validation

Permanent CTest target: `test_weather_perturbation`. It covers bitwise identity,
signed zero, scaling, cardinal and noncardinal rotation, geographic/grid frame
consistency, combined effects, deterministic repeats, calm wind, humidity bounds,
unchanged thermal fields, strict parser, round-trip and numerical overflow.

A standalone GCC C++17 compilation and test of the uploaded-source copy passed
in the assistant's environment; the full CMake configuration attempt there was
interrupted. MacBook build and CTest evidence are pending. No historical
perturbation runs, parallel equivalence, CUDA executions or new performance
results are claimed. The direct PARAM build and all driver integration are
deferred to subsequent steps. No calibration or operational warning claims.


## Step 08A.4.1 validation closure — 2027-01-02

Status: implemented and validated on Apple Silicon macOS.

Development parent:
d98cdb15ff625ebdfc2711f2f47c59770ffd06ee

Protected master and CUDA baseline:
6bec938c7014df1b9c9da4d415f04c8b48371be2

### Observed validation results

| Configuration | CTest results | Total CTest time |
|---|---:|---:|
| Release | 12/12 | 3.03 seconds |
| Debug | 12/12 | 3.13 seconds |

All 24 CTest executions passed.

The standalone weather perturbation test also passed
in both build configurations with the actual baseline
weather configuration.

Validated properties include identity, wind scaling,
rotation, coordinate-frame consistency, calm wind,
relative humidity, thermal field preservation,
strict configuration parsing and overflow rejection.

Both protected historical binary input checksums matched.
Existing propagation implementations and scenario
configuration files remained unchanged.

### Installation provenance

The original installer assumed that the Git root and
computational project root were identical.

The actual Git repository contains the computational
project in its wildfire-hpc-project subdirectory.

A corrected installer changed only the directory guard.
The original installer and computational payload were
preserved.

Original installer SHA-256:

88cd557b5b5f8eb379167c0330e5a96be622d819eac87940b1f370a06c1209c2

Corrected installer SHA-256:

fe8ad0c90538b05d0bd0cf6aab9085837c1853c13da6d22dcca5756e92e4784c

### Preserved evidence

See evidence/step-08a41/ for original compilation logs,
CTest results, mathematical tests, environment metadata,
installation provenance and SHA-256 manifests.

CTest durations are test-suite observations, not
wildfire propagation performance benchmarks.

### Validation scope and limitations

GDAL, OpenMP, MPI and CUDA were disabled for these
dependency-independent foundation builds.

The weather perturbation module is not yet integrated
into simulation executable weather providers.

No perturbed historical geographical simulation,
parallel weather equivalence, physical calibration
or probabilistic forecast validation is claimed.

### Next development checkpoint

Step 08A.4.2: integrate the shared weather perturbation
component into the portable sequential executable.

Preserve implicit and explicit identity behaviour,
existing scenario configuration, historical inputs,
output encodings and propagation algorithms.
