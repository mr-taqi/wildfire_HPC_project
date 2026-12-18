# Source Tree

This directory contains the C++ implementation
of the wildfire simulation engine.

## Implemented modules

- Grid.cpp: Contiguous grid storage and indexing.
- FireState.cpp: Synchronous double buffering.
- SpreadModel.cpp: Four-neighbour propagation.
- SequentialRunner.cpp: Timestep execution.
- main.cpp: Standalone synthetic simulation.

Public interfaces are located in include/.
Correctness tests are located in tests/.

The sequential implementation serves as the
reference for future parallel variants.

## Documentation

- docs/CPP_SIMULATION_FOUNDATION.md
- docs/SEQUENTIAL_SIMULATION.md
- docs/EXPERIMENT_001.md

## Planned modules

- Environment
- Arrival-time tracking
- OpenMPRunner
- MPIRunner
- Metrics
- OutputWriter
