# Source Tree

This directory contains the C++ implementation
of the wildfire simulation engine.

## Implemented modules

- Grid.cpp: Contiguous grid storage, indexing,
  dimensions and boundary checking.
- FireState.cpp: Independent state buffers,
  buffer switching and timestep management.

Public interfaces are located in include/.
Correctness tests are located in tests/.

The sequential implementation will serve as
the reference for all future parallel variants.

See docs/CPP_SIMULATION_FOUNDATION.md for
implementation details and test instructions.

## Planned modules

- SpreadModel
- SequentialRunner
- Environment
- OpenMPRunner
- MPIRunner
- Metrics
- OutputWriter
