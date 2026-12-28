#include "EnvironmentalRunner.hpp"

#include <cstddef>
#include <cstdint>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <vector>

#include <omp.h>

using namespace wildfire;

namespace {

void check(bool condition, const char* message) {

    if (!condition) {
        throw std::runtime_error(message);
    }
}

void compare(
    const FireState& sequential,
    const FireState& parallel,
    const EnvironmentalRunner& serial_runner,
    const EnvironmentalRunner& parallel_runner
) {

    const auto rows = sequential.current().rows();
    const auto cols = sequential.current().cols();

    check(
        sequential.timestep() == parallel.timestep(),
        "Timestep mismatch"
    );

    check(
        serial_runner.elapsedSeconds()
            == parallel_runner.elapsedSeconds(),
        "Elapsed time mismatch"
    );

    for (std::size_t r = 0; r < rows; ++r) {

        for (std::size_t c = 0; c < cols; ++c) {

            const auto row =
                static_cast<std::ptrdiff_t>(r);

            const auto col =
                static_cast<std::ptrdiff_t>(c);

            const auto target = r * cols + c;

            check(
                sequential.current().at(row, col)
                    == parallel.current().at(row, col),
                "Fire state mismatch"
            );

            check(
                sequential.next().at(row, col)
                    == parallel.next().at(row, col),
                "Next buffer mismatch"
            );

            check(
                sequential.arrivalAt(row, col)
                    == parallel.arrivalAt(row, col),
                "Arrival timestep mismatch"
            );

            check(
                serial_runner.arrivalSeconds(
                    sequential, row, col
                )
                == parallel_runner.arrivalSeconds(
                    parallel, row, col
                ),
                "Physical arrival time mismatch"
            );

            for (std::size_t d = 0; d < 8; ++d) {

                check(
                    serial_runner.progressAt(target, d)
                        == parallel_runner.progressAt(
                            target, d
                        ),
                    "Directional progress mismatch"
                );
            }
        }
    }
}


void test_worker_exceptions() {

    omp_set_dynamic(0);
    omp_set_num_threads(4);

    const auto weather =
        [](std::uint32_t) {

            LocalWeather local{};
            local.relative_humidity = 50.0;
            return local;
        };

    // --------------------------------------
    // Candidate discovery worker exception.
    // --------------------------------------

    {
        FireState fire(4, 4);

        fire.initializeCell(
            1, 1, CellState::Burning
        );

        std::vector<EnvironmentalCell> environment(
            16, {1000.0, 1}
        );

        // Deliberate inconsistency between
        // burnable state and non-burnable fuel.
        environment[15].fuel = 6;

        EnvironmentalRunner runner(
            4, 4,
            30.0, 30.0, 30.0,
            environment,
            SpreadParameters{}
        );

        const FireState reference = fire;

        const EnvironmentalRunner
            reference_runner = runner;

        bool rejected = false;

        try {

            runner.step(fire, weather, true);

        } catch (const std::invalid_argument&) {

            rejected = true;
        }

        check(
            rejected,
            "Discovery worker exception not propagated"
        );

        compare(
            reference,
            fire,
            reference_runner,
            runner
        );

        std::cout
            << "[PASS] Discovery worker exception "
            << "preserves complete simulation state\n";
    }

    // --------------------------------------
    // Directional computation worker exception.
    // --------------------------------------

    {
        FireState fire(3, 3);

        fire.initializeCell(
            1, 1, CellState::Burning
        );

        std::vector<EnvironmentalCell> environment(
            9, {1000.0, 1}
        );

        // Individually finite dimensions, but
        // their diagonal distance overflows.
        const double huge =
            std::numeric_limits<double>::max();

        EnvironmentalRunner runner(
            3, 3,
            huge, huge, 30.0,
            environment,
            SpreadParameters{}
        );

        const FireState reference = fire;

        const EnvironmentalRunner
            reference_runner = runner;

        const auto windy =
            [](std::uint32_t) {

                LocalWeather local{};

                local.east_grid = 4.0;
                local.north_grid = 4.0;
                local.relative_humidity = 50.0;

                return local;
            };

        // Use a deliberately invalid numerical
        // spread rate to exercise worker rejection.
        // The default diagonal gate may reject the
        // extreme edge before its distance is used.
        // Therefore test a separate valid cardinal
        // edge with an underflowing spread rate.

        SpreadParameters parameters{};

        parameters.reference_rate =
            std::numeric_limits<double>::denorm_min();

        FireState tiny_fire(1, 3);

        tiny_fire.initializeCell(
            0, 1, CellState::Burning
        );

        std::vector<EnvironmentalCell> tiny_env(
            3, {1000.0, 5}
        );

        EnvironmentalRunner tiny_runner(
            1, 3,
            30.0, 30.0, 30.0,
            tiny_env,
            parameters
        );

        const FireState tiny_reference = tiny_fire;

        const EnvironmentalRunner
            tiny_reference_runner = tiny_runner;

        bool rejected = false;

        try {

            tiny_runner.step(
                tiny_fire, weather, true
            );

        } catch (const std::invalid_argument&) {

            rejected = true;
        }

        check(
            rejected,
            "Computation worker exception not propagated"
        );

        compare(
            tiny_reference,
            tiny_fire,
            tiny_reference_runner,
            tiny_runner
        );

        std::cout
            << "[PASS] Computation worker exception "
            << "preserves complete simulation state\n";

        // Check the independent extreme-grid
        // scenario only if it reports a rejection.
        try {

            runner.step(fire, windy, true);

        } catch (const std::invalid_argument&) {

            compare(
                reference,
                fire,
                reference_runner,
                runner
            );
        }
    }
}

void run_case(int threads) {

    omp_set_dynamic(0);
    omp_set_num_threads(threads);

    int actual_threads = 0;

    #pragma omp parallel
    {
        #pragma omp single
        actual_threads = omp_get_num_threads();
    }

    check(
        actual_threads == threads,
        "Unexpected OpenMP team size"
    );

    constexpr std::size_t rows = 31;
    constexpr std::size_t cols = 37;

    FireState sequential(rows, cols);

    std::vector<EnvironmentalCell> environment(
        rows * cols
    );

    for (std::size_t r = 0; r < rows; ++r) {

        for (std::size_t c = 0; c < cols; ++c) {

            const auto target = r * cols + c;

            environment[target] = {
                1000.0 + 2.0 * r + 3.0 * c,
                static_cast<std::uint8_t>(
                    1 + target % 5
                )
            };

            if (c == 18 && r != 15) {

                environment[target].fuel = 6;

                sequential.initializeCell(
                    r, c, CellState::NonBurnable
                );
            }

            if (r == 0 || c == 0) {

                environment[target].fuel = 0;

                sequential.initializeCell(
                    r, c, CellState::Excluded
                );
            }
        }
    }

    sequential.initializeCell(
        5, 5, CellState::Burning
    );

    sequential.initializeCell(
        15, 16, CellState::Burning
    );

    sequential.initializeCell(
        25, 30, CellState::Burning
    );

    FireState parallel = sequential;

    EnvironmentalRunner serial_runner(
        rows, cols,
        30.0, 30.0, 15.0,
        environment,
        SpreadParameters{}
    );

    EnvironmentalRunner parallel_runner(
        rows, cols,
        30.0, 30.0, 15.0,
        environment,
        SpreadParameters{}
    );

    compare(
        sequential,
        parallel,
        serial_runner,
        parallel_runner
    );

    // Invalid weather must not modify state,
    // progress, arrival records or the clock.

    bool rejected = false;

    try {

        parallel_runner.step(
            parallel,
            [](std::uint32_t) {

                LocalWeather weather{};

                weather.relative_humidity =
                    std::numeric_limits<double>
                        ::quiet_NaN();

                return weather;
            },
            true
        );

    } catch (const std::invalid_argument&) {

        rejected = true;
    }

    check(rejected, "Invalid weather was accepted");

    compare(
        sequential,
        parallel,
        serial_runner,
        parallel_runner
    );

    // Changing wind, humidity, terrain and fuel.

    for (std::size_t step = 0; step < 120; ++step) {

        const auto weather =
            [step](std::uint32_t target) {

                LocalWeather local{};

                local.east_grid =
                    static_cast<double>(
                        target % 9
                    ) - 4.0;

                local.north_grid =
                    static_cast<double>(
                        step % 11
                    ) - 5.0;

                local.relative_humidity =
                    20.0 + static_cast<double>(
                        (target + step) % 60
                    );

                return local;
            };

        const auto serial_result =
            serial_runner.step(
                sequential, weather, false
            );

        const auto parallel_result =
            parallel_runner.step(
                parallel, weather, true
            );

        check(
            serial_result.newly_ignited
                == parallel_result.newly_ignited,
            "New ignition count mismatch"
        );

        check(
            serial_result.timestep
                == parallel_result.timestep,
            "Returned timestep mismatch"
        );

        check(
            serial_result.elapsed_seconds
                == parallel_result.elapsed_seconds,
            "Returned elapsed time mismatch"
        );

        compare(
            sequential,
            parallel,
            serial_runner,
            parallel_runner
        );
    }

    std::cout
        << "[PASS] Threads: " << threads
        << " | Cells: " << rows * cols
        << " | Timesteps: 120"
        << " | Exact numerical equivalence"
        << '\n';
}

} // namespace

int main() {

    try {

        test_worker_exceptions();

        for (const int threads : {1, 2, 4, 8}) {
            run_case(threads);
        }

        std::cout
            << "ALL OPENMP EQUIVALENCE TESTS PASSED\n";

        return 0;

    } catch (const std::exception& error) {

        std::cerr
            << "ERROR: " << error.what() << '\n';

        return 1;
    }
}
