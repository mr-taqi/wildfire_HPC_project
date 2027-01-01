# Experiment 014 — OpenMP full-domain scenario results

## Method and numerical correctness

The portable application was built in Release mode on Apple arm64 using Homebrew Clang 23.1.7, OpenMP 5.1 and GDAL 3.13.3. All 17 CTest tests and separate synthetic scenario tests passed. Six runs use the same 9,288,592-cell Nainital grid, historical weather, 157 initial ignitions, 60 updates of 30 s, and unchanged model parameters except the reference spread rate (0.10 or 0.20 m/s). The 1, 2 and 4-thread OpenMP outputs in both scenarios have identical state and arrival SHA-256 hashes to Step 08A.2. No full GDAL raster-output scenario run is claimed: the GDAL executable compiled and its missing-configuration CLI rejection was checked.

## Preliminary strong scaling

Speedup S(p) = T(1)/T(p); efficiency E(p) = S(p)/p × 100%. T(1) is the one-thread OpenMP propagation duration in the same build and scenario, not a separately compiled sequential executable.

| Scenario | Threads | Propagation (s) | Speedup | Efficiency | Reached cells |
|---|---:|---:|---:|---:|---:|
| baseline | 1 | 7.639126 | 1.000000 | 100.0000% | 26880 |
| baseline | 2 | 4.393841 | 1.738599 | 86.9299% | 26880 |
| baseline | 4 | 2.781663 | 2.746244 | 68.6561% | 26880 |
| reference_rate_high | 1 | 7.737310 | 1.000000 | 100.0000% | 66243 |
| reference_rate_high | 2 | 4.415514 | 1.752301 | 87.6151% | 66243 |
| reference_rate_high | 4 | 2.797672 | 2.765624 | 69.1406% | 66243 |

The timings are single runs, not repeated benchmark distributions. Thread count, scheduling, memory bandwidth and heterogeneous CPU cores can affect efficiency; no cause is established by these timings alone. Formal repeated benchmarking is deferred to Step 09B. These are experimental modelled reach results, not calibrated forecasts or operational warnings.

## Reproducibility

See `evidence/step-08a31/` for the original evidence, package source patch and launcher. The launcher is a historical snapshot referencing the pre-commit checkpoint; it is not intended to be rerun unchanged after this commit. Raw arrays and build binaries remain external, with hashes in `report.json`. The original ZIP members retain their byte content. COMMIT_SHA256SUMS uses repository-root paths and excludes itself.
