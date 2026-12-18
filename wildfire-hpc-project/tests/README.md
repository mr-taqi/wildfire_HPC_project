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
| Total | 30 |

## Running all tests

Run the following commands from the project root.

    (
    set -e

    for suite in grid fire_state spread_model \
        sequential_runner simulation_correctness
    do
        g++ -std=c++17 \
            -Wall -Wextra -Wpedantic -Werror \
            -O0 -g -Iinclude \
            src/Grid.cpp \
            src/FireState.cpp \
            src/SpreadModel.cpp \
            src/SequentialRunner.cpp \
            "tests/test_${suite}.cpp" \
            -o "/tmp/wildfire_test_${suite}"

        "/tmp/wildfire_test_${suite}"
    done

    echo "ALL 30 TESTS PASSED"
    )

Do not define NDEBUG when compiling these tests.

## Latest verified results

Date: 2026-12-18

All 30 correctness tests passed.

The standalone synthetic simulation also
completed successfully.

## Future validation

- Arrival-time tracking correctness.
- Environmental input validation.
- Wind-dependent diagonal propagation.
- Sequential and OpenMP equivalence.
- Sequential and MPI equivalence.
- Historical wildfire validation.
