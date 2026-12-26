#include "EnvironmentalRunner.hpp"

#include <cmath>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <string>
#include <vector>

using namespace wildfire;

namespace {

int passed = 0;

void check(
    bool condition,
    const std::string& message
) {

    if (!condition) {
        throw std::runtime_error(message);
    }

    ++passed;

    std::cout
        << "[PASS] "
        << message << '\n';
}

bool near(double a, double b) {

    return std::abs(a - b) < 1e-8;
}

LocalWeather calm() {

    LocalWeather local{};

    local.relative_humidity = 50.0;

    return local;
}

std::vector<EnvironmentalCell> flat(
    std::size_t rows,
    std::size_t cols
) {

    return std::vector<EnvironmentalCell>(
        rows * cols,
        {1000.0, 1}
    );
}

} // namespace

int main() {

    try {

        const auto neutral =
            [](std::uint32_t) {

                return calm();
            };

        const SpreadParameters parameters{};

        // ------------------------------------
        // Constant-rate physical travel time.
        // ------------------------------------

        {

            FireState fire(1, 3);

            fire.initializeCell(
                0, 0, CellState::Burning
            );

            EnvironmentalRunner runner(
                1, 3,
                30.0, 30.0,
                30.0,
                flat(1, 3),
                parameters
            );

            check(
                runner.arrivalSeconds(fire, 0, 0)
                    == 0.0,
                "Initial ignition arrival equals zero"
            );

            auto result = runner.step(
                fire, neutral
            );

            check(
                result.newly_ignited == 0,
                "No premature first-step ignition"
            );

            check(
                near(runner.progressAt(1, 1), 3.0),
                "Three metres accumulated per step"
            );

            check(
                near(result.elapsed_seconds, 30.0),
                "Physical clock advances correctly"
            );

            for (int i = 0; i < 8; ++i) {

                runner.step(fire, neutral);
            }

            check(
                fire.current().at(0, 1)
                    == CellState::Unburned,
                "Target remains unburned at 270 seconds"
            );

            check(
                near(runner.progressAt(1, 1), 27.0),
                "Travel progress persists across steps"
            );

            result = runner.step(fire, neutral);

            check(
                result.newly_ignited == 1,
                "Ignition occurs at completed travel distance"
            );

            check(
                fire.current().at(0, 1)
                    == CellState::Burning,
                "Target ignites at 300 seconds"
            );

            check(
                near(
                    runner.arrivalSeconds(fire, 0, 1),
                    300.0
                ),
                "Physical arrival time equals 300 seconds"
            );

            check(
                fire.current().at(0, 2)
                    == CellState::Unburned,
                "No same-step cascading ignition"
            );

            check(
                near(runner.progressAt(2, 1), 0.0),
                "Newly burning cell cannot spread immediately"
            );

            runner.step(fire, neutral);

            check(
                near(runner.progressAt(2, 1), 3.0),
                "New fire source spreads on following step"
            );

            for (int i = 0; i < 9; ++i) {

                runner.step(fire, neutral);
            }

            check(
                near(
                    runner.arrivalSeconds(fire, 0, 2),
                    600.0
                ),
                "Two-edge physical arrival time"
            );

            check(
                near(
                    runner.arrivalSeconds(fire, 0, 1),
                    300.0
                ),
                "First arrival time remains persistent"
            );
        }

        // ------------------------------------
        // Independent incoming fire fronts.
        // ------------------------------------

        {

            FireState fire(1, 3);

            fire.initializeCell(
                0, 0, CellState::Burning
            );

            fire.initializeCell(
                0, 2, CellState::Burning
            );

            EnvironmentalRunner runner(
                1, 3,
                30.0, 30.0,
                30.0,
                flat(1, 3),
                parameters
            );

            for (int i = 0; i < 5; ++i) {

                runner.step(fire, neutral);
            }

            check(
                near(runner.progressAt(1, 1), 15.0)
                && near(runner.progressAt(1, 3), 15.0),
                "Independent opposing-edge progress"
            );

            check(
                fire.current().at(0, 1)
                    == CellState::Unburned,
                "Incoming distances are not incorrectly added"
            );

            for (int i = 0; i < 5; ++i) {

                runner.step(fire, neutral);
            }

            check(
                near(
                    runner.arrivalSeconds(fire, 0, 1),
                    300.0
                ),
                "Multiple fronts preserve correct arrival"
            );
        }

        // ------------------------------------
        // Time-varying environmental rates.
        // ------------------------------------

        {

            FireState fire(1, 2);

            fire.initializeCell(
                0, 0, CellState::Burning
            );

            EnvironmentalRunner runner(
                1, 2,
                30.0, 30.0,
                30.0,
                flat(1, 2),
                parameters
            );

            runner.step(fire, neutral);

            const auto windy =
                [](std::uint32_t) {

                    auto local = calm();

                    local.east_grid = 5.0;

                    return local;
                };

            runner.step(fire, windy);

            check(
                near(
                    runner.progressAt(1, 1),
                    3.0 + 3.0 * std::exp(0.75)
                ),
                "Changing weather modifies accumulated travel"
            );
        }

        // ------------------------------------
        // Calm and wind-assisted diagonals.
        // ------------------------------------

        {

            FireState fire(2, 2);

            fire.initializeCell(
                1, 0, CellState::Burning
            );

            EnvironmentalRunner runner(
                2, 2,
                30.0, 30.0,
                30.0,
                flat(2, 2),
                parameters
            );

            runner.step(fire, neutral);

            check(
                near(runner.progressAt(1, 4), 0.0),
                "Calm wind prevents direct diagonal progress"
            );

            const auto northeast =
                [](std::uint32_t) {

                    auto local = calm();

                    local.east_grid = 4.0;
                    local.north_grid = 4.0;

                    return local;
                };

            runner.step(fire, northeast);

            const double distance =
                runner.progressAt(1, 4);

            check(
                distance > 0.0,
                "Aligned wind enables diagonal progress"
            );

            runner.step(fire, neutral);

            check(
                near(
                    runner.progressAt(1, 4),
                    distance
                ),
                "Temporarily ineligible diagonal progress pauses"
            );

            runner.step(fire, northeast);

            check(
                runner.progressAt(1, 4) > distance,
                "Diagonal propagation resumes when eligible"
            );
        }

        // ------------------------------------
        // Barriers and excluded cells.
        // ------------------------------------

        {

            FireState fire(1, 4);

            auto env = flat(1, 4);

            env[1].fuel = 6;
            env[3].fuel = 0;

            fire.initializeCell(
                0, 0, CellState::Burning
            );

            fire.initializeCell(
                0, 1, CellState::NonBurnable
            );

            fire.initializeCell(
                0, 3, CellState::Excluded
            );

            EnvironmentalRunner runner(
                1, 4,
                30.0, 30.0,
                30.0,
                env,
                parameters
            );

            for (int i = 0; i < 30; ++i) {

                runner.step(fire, neutral);
            }

            check(
                fire.current().at(0, 1)
                    == CellState::NonBurnable,
                "Non-burnable barrier remains unchanged"
            );

            check(
                fire.current().at(0, 2)
                    == CellState::Unburned,
                "Fire cannot cross a non-burnable barrier"
            );

            check(
                fire.current().at(0, 3)
                    == CellState::Excluded,
                "Excluded cell remains unchanged"
            );

            check(
                runner.arrivalSeconds(fire, 0, 1)
                    == FireState::NonBurnable,
                "Non-burnable arrival sentinel preserved"
            );

            check(
                runner.arrivalSeconds(fire, 0, 3)
                    == FireState::Excluded,
                "Excluded arrival sentinel preserved"
            );
        }

        // ------------------------------------
        // Diagonal corner barrier.
        // ------------------------------------

        {

            FireState fire(2, 2);

            auto env = flat(2, 2);

            env[0].fuel = 6;

            fire.initializeCell(
                0, 0, CellState::NonBurnable
            );

            fire.initializeCell(
                1, 0, CellState::Burning
            );

            EnvironmentalRunner runner(
                2, 2,
                30.0, 30.0,
                30.0,
                env,
                parameters
            );

            const auto northeast =
                [](std::uint32_t) {

                    auto local = calm();

                    local.east_grid = 4.0;
                    local.north_grid = 4.0;

                    return local;
                };

            runner.step(fire, northeast);

            check(
                near(runner.progressAt(1, 4), 0.0),
                "Diagonal corner-cutting prohibited"
            );
        }

        // ------------------------------------
        // Downwind versus upwind arrival.
        // ------------------------------------

        {

            FireState fire(1, 3);

            fire.initializeCell(
                0, 1, CellState::Burning
            );

            EnvironmentalRunner runner(
                1, 3,
                30.0, 30.0,
                10.0,
                flat(1, 3),
                parameters
            );

            const auto eastwind =
                [](std::uint32_t) {

                    auto local = calm();

                    local.east_grid = 5.0;

                    return local;
                };

            for (int i = 0; i < 70; ++i) {

                runner.step(fire, eastwind);
            }

            check(
                near(
                    runner.arrivalSeconds(fire, 0, 2),
                    150.0
                ),
                "Correct quantized downwind arrival"
            );

            check(
                near(
                    runner.arrivalSeconds(fire, 0, 0),
                    640.0
                ),
                "Correct quantized upwind arrival"
            );

            check(
                runner.arrivalSeconds(fire, 0, 2)
                    < runner.arrivalSeconds(fire, 0, 0),
                "Downwind fire reaches target earlier"
            );
        }

        // ------------------------------------
        // Input validation and rejected step.
        // ------------------------------------

        {

            FireState fire(1, 2);

            fire.initializeCell(
                0, 0, CellState::Burning
            );

            EnvironmentalRunner runner(
                1, 2,
                30.0, 30.0,
                30.0,
                flat(1, 2),
                parameters
            );

            bool rejected = false;

            try {

                runner.step(
                    fire,
                    [](std::uint32_t) {

                        auto local = calm();

                        local.relative_humidity =
                            std::numeric_limits<double>
                                ::quiet_NaN();

                        return local;
                    }
                );

            } catch (const std::invalid_argument&) {

                rejected = true;
            }

            check(
                rejected,
                "Invalid weather rejected"
            );

            check(
                fire.timestep() == 0
                && near(runner.elapsedSeconds(), 0.0)
                && near(runner.progressAt(1, 1), 0.0),
                "Rejected weather step preserves progress and clock"
            );

            runner.step(fire, neutral);

            check(
                near(runner.progressAt(1, 1), 3.0),
                "Runner remains usable after rejected weather"
            );
        }

        std::cout
            << "\nControlled propagation checks passed: "
            << passed
            << "\nALL ENVIRONMENTAL RUNNER TESTS PASSED\n";

        return 0;

    } catch (const std::exception& error) {

        std::cerr
            << "ERROR: "
            << error.what()
            << '\n';

        return 1;
    }
}
