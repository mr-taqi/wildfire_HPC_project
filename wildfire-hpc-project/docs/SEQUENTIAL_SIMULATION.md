# Sequential Wildfire Simulation

Date: 2026-12-18
Status: Initial deterministic baseline implemented and tested

## 1. Objective

Establish a computationally verified sequential
wildfire propagation engine that can serve as
the reference for future HPC implementations.

## 2. Implemented architecture

| Module | Responsibility |
| --- | --- |
| CellState | One-byte fire-state representation |
| Grid | Contiguous row-major cell storage |
| FireState | Synchronous double-buffer management |
| SpreadModel | Deterministic propagation rules |
| SequentialRunner | Simulation timestep execution |
| main.cpp | Standalone synthetic demonstration |

The implementation uses C++17 and standard-library
containers without external C++ dependencies.

## 3. Propagation model

The initial model is a deterministic cellular
automaton using the four-neighbour Von Neumann
neighbourhood.

Neighbour offsets:

    North: (-1, 0)
    South: ( 1, 0)
    West:  ( 0,-1)
    East:  ( 0, 1)

Direct diagonal propagation is not implemented.

## 4. State transition rules

| Current state | Condition | Next state |
| --- | --- | --- |
| Unburned | At least one burning neighbour | Burning |
| Unburned | No burning neighbours | Unburned |
| Burning | Any | Burning |
| Burned | Any | Burned |
| NonBurnable | Any | NonBurnable |
| Excluded | Any | Excluded |

Guaranteed ignition and persistent burning are
temporary computational baseline assumptions.

These rules are not calibrated physical wildfire
spread or fuel-consumption models.

## 5. Synchronous execution

For each timestep:

1. Read cell states from the current buffer.
2. Evaluate eligible neighbouring cells.
3. Calculate each cell's next state.
4. Write every cell into the next buffer.
5. Complete all writes.
6. Switch buffer roles and increment the timestep.

Newly ignited cells cannot propagate fire during
the same timestep in which they ignite.

## 6. SequentialRunner

SequentialRunner controls the number of requested
simulation timesteps.

It delegates individual timestep calculations
to SpreadModel.

A zero-step execution leaves the simulation
unchanged.

Repeated runner calls continue the existing
simulation without resetting its state.

## 7. Computational complexity

Let N represent the total number of grid cells
and T represent the number of timesteps.

- Time complexity per timestep: O(N)
- Total propagation complexity: O(TN)
- Fire-state storage complexity: O(N)
- Buffer role switching: O(1)
- Maximum neighbour checks per cell: 4

These are algorithmic complexity estimates,
not measured runtime performance results.

## 8. Correctness validation

| Test suite | Tests passed |
| --- | --- |
| Grid | 7/7 |
| FireState | 7/7 |
| SpreadModel | 8/8 |
| SequentialRunner | 4/4 |
| Extended correctness | 4/4 |
| Total | 30/30 |

Extended correctness tests verify:

- Forward production execution against an
  independently implemented reverse traversal.
- Multiple ignition sources.
- Single-cell grids for all five cell states.
- Complete synthetic experiment state validation.

Traversal comparison:

    9 x 11 cells x 12 timesteps = 1188 comparisons

Complete experiment comparison:

    9 x 9 cells x 13 snapshots = 1053 comparisons

All comparisons passed.

The tests provide correctness evidence for the
specified deterministic baseline and tested cases.

They do not establish universal correctness,
parallel thread safety or predictive accuracy.

## 9. Standalone executable

Build from the project root:

    g++ -std=c++17 -Wall -Wextra -Wpedantic \
        -Werror -O0 -g -Iinclude \
        src/Grid.cpp src/FireState.cpp \
        src/SpreadModel.cpp src/SequentialRunner.cpp \
        src/main.cpp \
        -o /tmp/wildfire_simulation

Execute:

    /tmp/wildfire_simulation

The executable displays a controlled synthetic
9 x 9 grid over 12 computational timesteps.

See EXPERIMENT_001.md for the recorded results.

## 10. HPC relevance

The current-state buffer is stable during each
timestep, and each next-state calculation writes
to a distinct destination cell.

This structure supports future data parallelism.

Future OpenMP and MPI implementations must
preserve the sequential transition semantics
and synchronous update contract.

Correctness equivalence must be established
before reporting speedup or scalability.

## 11. Current limitations

- Synthetic inputs only in the C++ executable.
- No physical timestep duration.
- No fuel consumption or burning duration.
- No terrain-dependent spread rates.
- No weather-dependent spread rates.
- No wind-dependent diagonal propagation.
- No dedicated arrival-time tracking module.
- No OpenMP or MPI implementation.
- No measured HPC performance results.
- No historical wildfire accuracy validation.

The current executable is not an operational
wildfire prediction or emergency-warning system.

## 12. Next development checkpoint

Establish a reproducible build and test workflow.

Subsequent development will introduce arrival
timestep tracking and real-world raster inputs
without changing the verified baseline behaviour
unless explicitly required and documented.
