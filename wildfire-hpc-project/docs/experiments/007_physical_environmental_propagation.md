# Experiment 007 - Physical Environmental Propagation

Date: 26 December 2026.

## Objective

Convert environmental rates into synchronous ignition
updates using independent directed-edge travel progress.

## Implementation

- include/EnvironmentalRunner.hpp
- src/EnvironmentalRunner.cpp
- tests/test_environmental_runner.cpp

Each target owns eight incoming progress values.

For each eligible edge, progress increases by the
spread rate multiplied by the timestep duration.

A target ignites when at least one incoming edge
completes its required distance.

Progress values from different sources are not summed.

Temporarily ineligible diagonal progress is paused.

The implementation uses target-centred traversal,
receiving-cell weather and existing synchronous
double-buffer updates.

Burning remains persistent.

The arrival time is the first ignition timestep
multiplied by the fixed timestep duration.

The mathematical reference is
../MATHEMATICAL_FOUNDATIONS.md.

## Controlled results

- 30-metre neutral forest traversal: 300 seconds.
- Two consecutive neutral edges: 600 seconds.
- Downwind traversal with 10-second steps: 150 seconds.
- Upwind traversal with 10-second steps: 640 seconds.
- Independent incoming fronts: PASS.
- Changing weather: PASS.
- Diagonal pause and resume: PASS.
- Barrier and corner-cutting rules: PASS.
- Synchronous update: PASS.
- Invalid weather rejection: PASS.

Detailed controlled runner checks: 34/34.

## Regression results

| Configuration | Result |
|---|---|
| Core Debug | 10/10 |
| Core Release | 10/10 |
| Geographical Debug | 12/12 |
| Geographical Release | 12/12 |

Total: 44/44 CTest suite executions.

## Limitations

The experimental timestep is configurable.
Physical spread parameters remain uncalibrated.

Arrival estimates are quantized to timestep boundaries.

Persistent burning does not model fuel consumption
or finite burn duration.

Full geographical environmental execution has not
yet been validated.

The current progress representation requires eight
Float64 values per rectangular simulation cell.

Next milestone: full Nainital environmental simulation.
