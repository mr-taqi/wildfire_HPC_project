# Step 08A.3.1 — Configurable OpenMP scenarios

## Scope and contract

Both the original GDAL application and portable reference application accept a trailing `--scenario FILE`. The portable application retains its executable name for compatibility, defaults to sequential execution, and accepts `WILDFIRE_EXECUTION_MODE=openmp` when built with OpenMP. The existing OpenMP implementation in EnvironmentalRunner is reused without changes. The eight parameters are validated by the existing ScenarioConfig/EnvironmentalSpread contract. No changes to the spread equation, input datasets, timestep or state encoding are made.

The eight incoming-edge progress values still accumulate using `p_next = p_current + R * dt` for eligible burning-source edges. OpenMP distributes independent row discovery and candidate computations; ignition commitment and synchronous state advancement preserve the existing algorithm. The scenario configuration changes R, not the parallel algorithm.

## Validation protocol

Run the portable CLI regression with explicit baseline and high-rate configurations at 1, 2 and 4 threads. Verify state and arrival arrays byte-for-byte against the sequential reference for each scenario. The synthetic 1x8 fixture must reach 2 and 4 cells respectively. Verify implicit defaults and reject malformed invocations. For the full Nainital experiment (9,288,592 cells, 60 updates, 30 s timestep), compare both output hashes with Step 08A.2 (26,880 and 66,243 reached cells). Verify original inputs remain immutable. Record compiler, team size, configuration, hashes and propagation duration; single-run timings are correctness evidence, not a formal scalability benchmark. The GDAL entry point is compiled and its CLI checked separately; full raster-output validation is not claimed by the portable comparison.

All scenarios remain experimental; no calibrated wildfire probability or operational warning is implied. Full-domain and platform results must be appended after actual execution.
