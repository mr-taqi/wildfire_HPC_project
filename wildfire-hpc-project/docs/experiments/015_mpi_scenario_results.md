# Experiment 015 — MPI full-domain scenario results

## Method and numerical correctness

The MPI application was built in Release mode on Apple arm64 using AppleClang 21.0.0.21000503 and Open MPI 5.0.11 (CMake MPI API version 3.1). All 24 CTest tests and separate nine-case synthetic MPI scenario tests passed. The synthetic fixture compares three scenarios across 1, 2 and 4 ranks, including a configuration changing all eight parameters. Six historical runs use the same 9,288,592-cell Nainital grid, weather, 157 initial ignitions, 60 updates of 30 s, and unchanged model parameters except the reference spread rate (0.10 or 0.20 m/s). The 1, 2 and 4-rank MPI outputs in both scenarios have identical state and arrival SHA-256 hashes to Step 08A.2. Both scenarios also reproduce the Step 08A.3.1 OpenMP results. These MPI experiments ran on one MacBook, not across HPC nodes.

## Preliminary strong scaling

Speedup S(p) = T(1)/T(p); efficiency E(p) = S(p)/p × 100%. T(1) is the one-rank MPI propagation duration in the same build and scenario, not a separately compiled sequential executable.

| Scenario | Ranks | Propagation (s) | Speedup | Efficiency | Reached cells |
|---|---:|---:|---:|---:|---:|
| baseline | 1 | 8.414913 | 1.000000 | 100.0000% | 26880 |
| baseline | 2 | 4.785659 | 1.758360 | 87.9180% | 26880 |
| baseline | 4 | 2.975875 | 2.827711 | 70.6928% | 26880 |
| reference_rate_high | 1 | 8.538322 | 1.000000 | 100.0000% | 66243 |
| reference_rate_high | 2 | 4.800509 | 1.778628 | 88.9314% | 66243 |
| reference_rate_high | 4 | 2.988297 | 2.857253 | 71.4313% | 66243 |

The timings are single runs, not repeated benchmark distributions. Rank count, communication, scheduling, memory bandwidth and heterogeneous CPU cores can affect efficiency; no cause is established by these timings alone. Formal repeated and multi-node benchmarking is deferred to Step 09B. These are experimental modelled reach results, not calibrated forecasts or operational warnings.

## Reproducibility

See `evidence/step-08a32/` for the original evidence, package source patch and launcher. The launcher is a historical snapshot referencing the pre-commit checkpoint; it is not intended to be rerun unchanged after this commit. Raw arrays and build binaries remain external, with hashes in `report.json`. The original ZIP members retain their byte content, including the trailing blank line in the MPI version log. The archived unified diff is checked by hash rather than whitespace rules; only the version log permits blank lines at EOF. COMMIT_SHA256SUMS uses repository-root paths and excludes itself.
