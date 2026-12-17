# Correctness Tests

The sequential implementation must be verified
before parallel optimization.

## Current tests

- test_grid.cpp: Seven Grid correctness tests.
- test_fire_state.cpp: Seven FireState tests.

## Running the tests

Run from the project root.

    g++ -std=c++17 -Wall -Wextra -Wpedantic \
        -Werror -O0 -g -Iinclude \
        src/Grid.cpp tests/test_grid.cpp \
        -o /tmp/wildfire_grid_tests

    /tmp/wildfire_grid_tests

    g++ -std=c++17 -Wall -Wextra -Wpedantic \
        -Werror -O0 -g -Iinclude \
        src/Grid.cpp src/FireState.cpp \
        tests/test_fire_state.cpp \
        -o /tmp/wildfire_fire_state_tests

    /tmp/wildfire_fire_state_tests

Do not define NDEBUG when compiling these tests.

## Latest verified results

Date: 2026-12-17

Grid: 7/7 passed.
FireState: 7/7 passed.

## Future tests

- Four-neighbour propagation.
- Synchronous timestep correctness.
- Boundary and barrier handling.
- Wind-dependent diagonal propagation.
- Sequential and parallel result equivalence.
