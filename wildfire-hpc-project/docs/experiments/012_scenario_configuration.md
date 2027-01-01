# Step 08A.1 — Explicit environmental spread configuration

## Scope

Introduce a strict, complete eight-field `key=value` scenario format for the portable sequential reference application. This is the first bounded step of configurable scenarios, not the complete ensemble system. The weather binary, fuel factors, propagation, timestep and geographical inputs are unchanged. The GDAL, OpenMP application, MPI and CUDA entry points retain their original behavior until subsequent integration.

## Mathematical contract

The existing environmental edge model uses `reference_rate`, `wind_coefficient`, `slope_coefficient`, `humidity_coefficient`, `reference_humidity`, `maximum_rate`, `diagonal_minimum_wind` and `diagonal_maximum_angle`. For an eligible edge, let `w` be the directional wind projection in m/s, `g` the directional terrain gradient, `H` relative humidity in percent, and `F` the target fuel factor. With `E(x)=exp(clamp(x,-10,10))`, the rate in m/s is

`R = min(Rmax, R0 * F * E(kw*w) * E(ks*g) * E(kh*(Href-H)/100))`.

The diagonal wind threshold is in m/s and maximum alignment angle is in degrees. The original eligibility and corner rules are unchanged. Validation delegates to `EnvironmentalSpread`, including positive rates, maximum >= reference, nonnegative coefficients, humidity in [0,100], positive diagonal wind threshold and angle in [0,90].

`baseline.conf` reproduces all eight defaults. `reference_rate_high.conf` doubles R0 from 0.10 to 0.20 m/s, holding all other inputs fixed. This is an uncalibrated sensitivity experiment, not historical or operational forecast evidence. For example, with fuel factor 1, zero wind and slope, and H=Href, R is 0.10 or 0.20 m/s respectively (before any maximum-rate cap).

## Reproducibility

The portable sequential application accepts a trailing `--scenario FILE`, optionally after the existing output prefix. The file must explicitly specify every field exactly once; unknown keys, malformed/nonfinite values and invalid combinations are rejected. The effective configuration is printed at round-trip precision. Omission preserves legacy defaults. Comments begin with `#`. Use a new output prefix for every run.

## Validation

Local Linux direct C++ build and parser test: passed. Synthetic 1x8 portable grid and weather fixture: original executable vs candidate defaults and explicit baseline produced byte-identical state and arrival arrays. The high-reference-rate scenario reached four cells versus two for baseline; missing and malformed files failed before producing output. No full geographical data were available in the authoring environment. A full CMake build with GDAL/OpenMP enabled was attempted but did not finish within the execution limit. MacBook build, full test suite and real-domain regression remain pending. This document is preliminary; archive actual logs before committing.
