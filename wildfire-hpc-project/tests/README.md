# Correctness Tests

Computational correctness must be established
before parallel optimization.

## Implemented test suites

| File | Tests |
| --- | ---: |
| test_grid.cpp | 7 |
| test_fire_state.cpp | 7 |
| test_spread_model.cpp | 8 |
| test_sequential_runner.cpp | 4 |
| test_simulation_correctness.cpp | 4 |
| test_arrival_time.cpp | 13 |
| Total | 43 |

## Running all tests

Run these commands from the project root.

### Debug configuration

    cmake -S . -B build/debug -DCMAKE_BUILD_TYPE=Debug -DBUILD_TESTING=ON
    cmake --build build/debug --parallel 4
    (cd build/debug && ctest --output-on-failure)

### Release configuration

    cmake -S . -B build/release -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON
    cmake --build build/release --parallel 4
    (cd build/release && ctest --output-on-failure)

CTest registers six executables containing
43 documented correctness test cases.

All test executables link against wildfire_core.

## Assertion policy

Release builds normally define NDEBUG.

The CMake configuration applies -UNDEBUG to
GCC and Clang test targets after -DNDEBUG.

Runtime assertions remain active in optimized
test executables.

## Debug and Release equivalence

    ./build/debug/wildfire_sim > build/debug/simulation_output.txt
    ./build/release/wildfire_sim > build/release/simulation_output.txt
    diff -u build/debug/simulation_output.txt build/release/simulation_output.txt

The deterministic synthetic simulation is
expected to produce identical textual output.

## Latest verified results

Date: 2026-12-24

Environment:

- Apple Silicon macOS (ARM64).
- Apple Clang 21.0.0.
- CMake 4.5.2.
- C++17.

| Test suite | Debug | Release |
| --- | --- | --- |
| Grid | Passed | Passed |
| FireState | Passed | Passed |
| SpreadModel | Passed | Passed |
| SequentialRunner | Passed | Passed |
| Simulation correctness | Passed | Passed |
| Arrival time | Passed | Passed |

- Debug: 6/6 suites passed.
- Release: 6/6 suites passed.
- All 43 documented correctness cases passed
  in both configurations.
- Release assertion flags verified for all
  six test executables.
- Standalone synthetic simulation successful.
- Debug and Release outputs identical.
- Generated build artifacts excluded from Git.

Computational correctness has been established
for the tested scenarios.

Physical predictive accuracy, HPC performance,
and PARAM portability remain unverified.

## Arrival-time spatial validation

Both build configurations passed:

- Experiment state comparisons: 1053.
- Experiment arrival comparisons: 1053.
- Traversal state comparisons: 1188.
- Traversal arrival comparisons: 1188.

Complete standalone simulation outputs,
including arrival matrices, are identical.

See [Arrival-Time Tracking](../docs/ARRIVAL_TIME_TRACKING.md).

## Future validation

- Arrival timestep overflow-boundary testing.
- Environmental input validation.
- Wind-dependent diagonal propagation.
- Sequential and OpenMP equivalence.
- Sequential and MPI equivalence.
- Historical wildfire validation.

## Geographical validation checkpoint - 2026-12-24

The original six core test suites contain
43 documented correctness cases.

The optional test_geo_raster.cpp executable
adds 28 geographical cases.

| Geographical test category | Cases |
| --- | ---: |
| Raster loading and access | 11 |
| Raster alignment | 9 |
| State initialization | 8 |
| Total | 28 |

Total distinct documented cases with GDAL: 71.

| Configuration | Suites passed | Cases passed |
| --- | --- | --- |
| Core Debug | 6/6 | 43/43 |
| Core Release | 6/6 | 43/43 |
| Geographical Debug | 7/7 | 71/71 |
| Geographical Release | 7/7 | 71/71 |

GDAL-enabled configuration:

    cmake -S . -B build/geo-debug -DCMAKE_BUILD_TYPE=Debug -DBUILD_TESTING=ON -DWILDFIRE_ENABLE_GDAL=ON

    cmake --build build/geo-debug --parallel 4

    (cd build/geo-debug && ctest --output-on-failure)

Geographical initialization output is
identical between Debug and Release.

The original synthetic output is identical
across all four configurations.

The missing-file GDAL error message during
negative testing is expected.

See [Experiment 002](../docs/EXPERIMENT_002.md).

## CPU runner closure - 2026-12-30

The current combined Release build enables GDAL,
OpenMP, MPI and optional Python runner regression tests.

The complete configuration registers 26 CTest entries:

- 25 existing computational regression entries.
- One Python orchestration regression entry containing
  12 individually executed test cases.

All 26 entries and all 12 Python cases passed.

The Python cases cover historical log acceptance,
incorrect burning-cell counts, incomplete updates,
missing correctness markers, obsolete log fields,
missing fields, duplicate fields, CPU exporter directory
ownership, MPI directory creation and reconstruction
reference-file correctness.

Run independently:

    python3 tests/test_project_runner.py

The CMake option WILDFIRE_ENABLE_RUNNER_TESTS enables
CTest registration. It defaults to OFF for standalone
C++ builds and is enabled by the universal runner.

The mocked orchestration tests do not replace actual
simulation validation. Real geographical equivalence
was established by the uninterrupted demonstration.

## CUDA and universal workflow regression tests

`test_environmental_cuda.cpp` contains permanent synthetic CPU-CUDA tests.
Compile using `scripts/param/build_cuda.sh` and execute in an appropriate
Slurm GPU allocation, not on login nodes.

`test_cuda_workflow.py` contains fourteen Python cases covering dispatch,
evidence integrity, malformed manifests, coverage, provenance and live
execution protection.

```bash
python tests/test_cuda_workflow.py -v
```

The validated MacBook CPU-compatible CTest configuration passed all 27 entries.
The CUDA C++ regression executable was independently validated on PARAM.
