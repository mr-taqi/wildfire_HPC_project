# C++ Simulation Foundation

Date: 2026-12-17
Status: Grid and FireState implemented and tested

## 1. Objective

Establish a reusable sequential C++ foundation
for the wildfire simulation engine before
implementing fire propagation and parallelization.

## 2. Development environment

- Language standard: C++17
- Compiler: Apple Clang 21.0.0
- Architecture: ARM64
- Available CPU cores: 8
- Build method: Direct compiler invocation
- CMake: Not currently installed

No external C++ libraries are required for
the current implementation.

## 3. Source structure

| File | Responsibility |
| --- | --- |
| include/CellState.hpp | Fire-state enumeration |
| include/Grid.hpp | Grid interface |
| src/Grid.cpp | Grid implementation |
| include/FireState.hpp | Double-buffer interface |
| src/FireState.cpp | Buffer and timestep management |
| tests/test_grid.cpp | Grid correctness tests |
| tests/test_fire_state.cpp | FireState correctness tests |

## 4. Cell-state representation

CellState is an enum class with std::uint8_t
as its underlying type.

| Value | State |
| --- | --- |
| 0 | Unburned |
| 1 | Burning |
| 2 | Burned |
| 3 | NonBurnable |
| 4 | Excluded |

Each cell state occupies one byte.

Fire-state codes are independent of the
geospatial fuel classification codes.

Burning-duration behaviour is not yet defined.

## 5. Grid module

The Grid class stores cell states in a contiguous
one-dimensional std::vector.

Row-major indexing:

    index = row * columns + column

Implemented capabilities:

- Grid dimensions and total cell count.
- Configurable initial cell state.
- Signed coordinate boundary checking.
- Checked cell access.
- Mutable and const cell access.
- Rejection of zero-sized grids.
- Coordinate and storage capacity checks.

Contiguous storage supports predictable memory
access and future HPC optimization.

## 6. FireState module

The FireState class owns two independent Grid
objects using std::array<Grid, 2>.

The current buffer is exposed through a const
reference.

The next buffer is modified through setNext().

Initial cell states are assigned to both buffers.

After completing a timestep, the active buffer
index is switched:

    current_index = 1 - current_index

The timestep counter is then incremented.

Buffer switching has O(1) complexity and does
not copy the cell arrays.

## 7. Synchronous update contract

During a simulation timestep:

1. Read states from the current buffer.
2. Calculate each cell's next state.
3. Write every cell into the next buffer.
4. Complete all writes before advancing.
5. Switch buffer roles.

The current buffer must not be modified during
transition calculations.

The caller must complete every next-buffer write.
FireState does not independently verify that
all cells have been updated.

The initializeCell() method must only be used
during initialization, before propagation begins.

References to the current buffer must not be
retained across timestep advancement.

For future parallel execution, all worker threads
must complete their writes before buffer switching.

## 8. Memory considerations

Full Nainital grid:

- Rows: 2456
- Columns: 3782
- Total cells: 9288592

One-byte fire-state storage:

- Single buffer: approximately 8.86 MiB
- Double buffer: approximately 17.72 MiB

Equivalent double buffering with 32-bit integers
would require approximately 70.87 MiB.

The one-byte representation reduces fire-state
storage by 75 percent.

These estimates exclude environmental arrays,
container overhead and other simulation data.

## 9. Correctness testing

### Grid tests

- Grid dimensions
- Initial cell states
- Row-major indexing
- Boundary checking
- Cell state modification
- Invalid access rejection
- Invalid dimension rejection

Result: 7/7 passed.

### FireState tests

- Initial buffers
- Initialization of both buffers
- Buffer independence
- Buffer role switching
- Repeated timestep advancement
- Invalid next-buffer access rejection
- Late initialization rejection

Result: 7/7 passed.

Grid regression tests also passed after the
FireState implementation.

Total: 14/14 tests passed.

## 10. Reproducibility

Run from the project root.

Grid tests:

    g++ -std=c++17 -Wall -Wextra -Wpedantic \
        -Werror -O0 -g -Iinclude \
        src/Grid.cpp tests/test_grid.cpp \
        -o /tmp/wildfire_grid_tests

    /tmp/wildfire_grid_tests

FireState tests:

    g++ -std=c++17 -Wall -Wextra -Wpedantic \
        -Werror -O0 -g -Iinclude \
        src/Grid.cpp src/FireState.cpp \
        tests/test_fire_state.cpp \
        -o /tmp/wildfire_fire_state_tests

    /tmp/wildfire_fire_state_tests

Assertions must remain enabled when running
these correctness tests.

## 11. Current limitations

The implementation manages grid storage and
fire-state buffers only.

Actual fire propagation, burning duration,
geospatial input loading, wind effects, terrain
effects and parallel execution are not implemented.

No runtime performance or predictive accuracy
claims have been established.

## 12. Next development checkpoint

Implement a deterministic four-neighbour
SpreadModel using synchronous double buffering.

Verify propagation patterns, boundary handling,
non-burnable barriers, excluded cells and the
absence of within-timestep cascading ignition.


## 13. Subsequent development - 2026-12-24

Sections 1 through 12 describe the original
foundation milestone on 2026-12-17.

The project has subsequently implemented:

- Deterministic four-neighbour propagation.
- SequentialRunner and standalone simulation.
- Permanent CMake and CTest configuration.
- Persistent arrival-time tracking.

CMake 4.5.2 is now installed on the macOS
development machine.

FireState now owns a single persistent
four-byte-per-cell arrival array in addition
to its two state buffers.

For the Nainital reference grid:

- Double-buffered state payload: 17.72 MiB.
- Arrival array payload: 35.43 MiB.
- Combined payload: approximately 53.15 MiB.

The buffer role switch remains O(1), but the
complete advance operation is now O(N)
because arrival recording requires a scan.

There are now six CTest suites containing
43 documented correctness cases.

All passed in Debug and Release on macOS.

See [Arrival-Time Tracking](ARRIVAL_TIME_TRACKING.md)
and [project README](../README.md) for the
current implementation and build workflow.
