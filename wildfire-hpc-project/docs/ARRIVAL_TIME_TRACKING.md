# Arrival-Time Tracking

Date: 2026-12-24

Status: IMPLEMENTED AND VALIDATED ON MACOS

## 1. Objective

Record the first committed ignition timestep
of every eligible simulation cell.

Arrival-time information provides the foundation
for future fire-arrival estimation, critical
asset exposure analysis and decision support.

## 2. Data representation

ArrivalTime uses std::int32_t and occupies
four bytes per cell.

A single persistent, contiguous arrival array
is owned by FireState.

The arrival array uses the same row-major
indexing as the fire-state grids.

| Value | Meaning |
| --- | --- |
| -1 | Excluded cell |
| -2 | Non-burnable cell |
| -3 | Unreached cell |
| -4 | Unknown prior ignition |
| 0 | Initial ignition |
| Positive integer | First ignition timestep |

Initially burned cells have an unknown prior
ignition time rather than an invented arrival.

## 3. Initialization

The FireState constructor initializes the
arrival array according to the initial state.

initializeCell() updates both state buffers
and the corresponding initial arrival record.

Initialization is restricted to timestep zero.

arrivalAt() provides checked, read-only
access to individual arrival records.

## 4. Recording algorithm

Arrival records are updated inside advance()
after the next-state calculations are complete.

A new arrival is recorded only when:

- The stored arrival is Unreached.
- The current cell state is Unburned.
- The next cell state is Burning.

The recorded value is:

    arrival = current_timestep + 1

Previously recorded arrival values are preserved.

Proposed next-buffer writes do not immediately
modify arrival records.

An ignition cancelled before advancement
does not produce an arrival record.

## 5. Synchronous update contract

1. Read the current state buffer.
2. Calculate all next cell states.
3. Complete every next-buffer write.
4. Record newly committed ignition timesteps.
5. Switch current and next buffer roles.
6. Increment the simulation timestep.

The four-neighbour propagation rules remain
unchanged.

FireState does not independently enforce all
possible cell-state transition constraints.

The caller must complete all next-buffer
writes before invoking advance().

## 6. Integer range protection

The largest representable arrival timestep is
2147483647.

advance() checks timestep limits before
modifying arrival records or buffer roles.

The overflow guard has not been directly
tested at its numerical boundary.

## 7. Computational complexity

For N simulation cells:

| Operation | Complexity |
| --- | --- |
| Arrival array initialization | O(N) |
| Arrival lookup | O(1) |
| Arrival recording per timestep | O(N) |
| Buffer role switching | O(1) |
| Complete advance operation | O(N) |
| Arrival matrix output | O(N) |

The arrival-recording pass introduces an
additional full-grid traversal per timestep.

Its runtime overhead has not been benchmarked.

## 8. Memory requirements

Nainital reference grid:

- Rows: 2456
- Columns: 3782
- Cells: 9288592

| Storage | Bytes per cell | Approximate MiB |
| --- | ---: | ---: |
| Current state | 1 | 8.86 |
| Next state | 1 | 8.86 |
| Arrival time | 4 | 35.43 |
| Total | 6 | 53.15 |

Total cell-storage payload: 55731552 bytes.

These estimates exclude vector overhead,
environmental arrays, geospatial inputs,
temporary buffers and other model data.

The full Nainital grid has not yet been
loaded into the C++ simulation.

## 9. Correctness tests

The arrival-time test executable contains
13 documented test cases.

1. Default arrival records.
2. All constructor states.
3. Mixed initialization.
4. Initialization overwrite.
5. Invalid arrival access.
6. Uncommitted state handling.
7. Committed arrival recording.
8. Sequential arrival timesteps.
9. Permanent first arrival.
10. Blocked and unreachable arrivals.
11. Multiple ignition arrivals.
12. No spontaneous arrival.
13. Cancelled ignition handling.

Existing regression tests remain successful.

## 10. Spatial validation

Experiment 001:

- Grid: 9 x 9.
- Snapshots: 13.
- State comparisons: 1053.
- Arrival comparisons: 1053.

Traversal-order independence:

- Grid: 9 x 11.
- Timesteps compared: 12.
- State comparisons: 1188.
- Arrival comparisons: 1188.

All comparisons passed in both Debug and
Release configurations.

Total spatial comparisons per configuration:
4482.

## 11. Standalone simulation result

| Parameter | Result |
| --- | ---: |
| Reached cells | 72 |
| Unreached cells | 0 |
| Non-burnable cells | 5 |
| Excluded cells | 4 |
| Unknown prior arrivals | 0 |
| Latest arrival timestep | 12 |
| Total classified cells | 81 |

The generated arrival matrix matches the
previously established Experiment 001
reference matrix.

## 12. Reproducibility

Validation environment:

- Apple Silicon macOS, ARM64.
- Apple Clang 21.0.0.
- CMake 4.5.2.
- C++17.

Debug: 6/6 CTest suites passed.

Release: 6/6 CTest suites passed.

All 43 documented correctness cases passed
in each configuration.

Release optimization and active test
assertions were verified from compiler flags.

Complete standalone simulation outputs were
identical between Debug and Release.

SHA-256 checksum for both output files:

    2a7fbe3c090ddc6a9898b1a53558e978aa124ce2516291b792fb3c3b6169aa70

See README.md and tests/README.md for build
and execution instructions.

## 13. HPC considerations

Arrival records are stored contiguously,
supporting predictable memory traversal.

Future OpenMP execution must complete all
next-state writes before committing arrivals.

Future MPI execution must preserve arrival
records for each owned domain cell and ensure
consistent global timestep bookkeeping.

Parallel correctness and scalability have
not yet been established.

The sequential implementation serves as the
computational reference for future parallel
comparisons.

## 14. Limitations

- Arrival values are computational timesteps.
- No conversion to physical time is established.
- Burning duration remains undefined.
- Environmental spread factors are not integrated.
- Real-world raster loading remains pending.
- PARAM portability remains unverified.
- Runtime overhead has not been benchmarked.
- Historical predictive accuracy is unverified.
- No operational warning capability is claimed.

## 15. Next development checkpoint

Inspect and integrate the validated Nainital
raster inputs into the sequential C++ model.

Preserve the grid contract, static domain
classification, synchronous updates and
arrival-record correctness.
