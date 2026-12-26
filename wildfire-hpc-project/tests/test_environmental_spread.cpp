#include "EnvironmentalSpread.hpp"

#include <cmath>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <string>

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
        << message
        << '\n';
}

bool near(
    double a,
    double b,
    double tolerance = 1e-10
) {

    return std::abs(a - b) <= tolerance;
}

template<class Function>
void rejects(
    Function function,
    const std::string& message
) {

    bool failed = false;

    try {
        function();
    } catch (const std::invalid_argument&) {
        failed = true;
    }

    check(failed, message);
}

SpreadEdge flatEdge() {

    return {
        0, 1,
        30.0, 30.0,
        1000.0, 1000.0,
        1, 1,
        true, true, true
    };
}

LocalWeather calmWeather() {

    LocalWeather weather{};

    weather.relative_humidity = 50.0;

    return weather;
}

} // namespace

int main() {

    try {

        const EnvironmentalSpread model(
            SpreadParameters{}
        );

        auto edge = flatEdge();

        auto weather = calmWeather();

        const auto baseline =
            model.evaluate(edge, weather);

        check(
            baseline.eligible,
            "Cardinal baseline eligible"
        );

        check(
            near(baseline.rate_ms, 0.10),
            "Neutral environment reference rate"
        );

        check(
            near(baseline.distance_m, 30.0),
            "Cardinal travel distance"
        );

        weather.east_grid = 5.0;

        const auto downwind =
            model.evaluate(edge, weather);

        check(
            downwind.rate_ms
                > baseline.rate_ms,
            "Downwind spread accelerated"
        );

        check(
            near(
                downwind.wind_along_ms,
                5.0
            ),
            "Correct assisting wind projection"
        );

        edge.col_offset = -1;

        const auto upwind =
            model.evaluate(edge, weather);

        check(
            upwind.rate_ms
                < baseline.rate_ms,
            "Upwind spread reduced"
        );

        check(
            near(
                upwind.wind_along_ms,
                -5.0
            ),
            "Correct opposing wind projection"
        );

        edge.col_offset = 0;
        edge.row_offset = -1;

        const auto crosswind =
            model.evaluate(edge, weather);

        check(
            near(
                crosswind.rate_ms,
                baseline.rate_ms
            ),
            "Crosswind leaves reference rate unchanged"
        );

        weather = calmWeather();

        edge = flatEdge();

        edge.target_elevation = 1009.0;

        const auto uphill =
            model.evaluate(edge, weather);

        check(
            near(uphill.terrain_gradient, 0.3),
            "Correct directional uphill gradient"
        );

        check(
            uphill.rate_ms
                > baseline.rate_ms,
            "Uphill spread accelerated"
        );

        edge.target_elevation = 991.0;

        check(
            model.evaluate(edge, weather).rate_ms
                < baseline.rate_ms,
            "Downhill spread reduced"
        );

        edge = flatEdge();

        edge.target_fuel = 2;

        check(
            near(
                model.evaluate(
                    edge, weather
                ).rate_ms,
                0.12
            ),
            "Shrub fuel multiplier"
        );

        edge.target_fuel = 3;

        check(
            near(
                model.evaluate(
                    edge, weather
                ).rate_ms,
                0.11
            ),
            "Grass fuel multiplier"
        );

        edge.target_fuel = 4;

        check(
            near(
                model.evaluate(
                    edge, weather
                ).rate_ms,
                0.06
            ),
            "Cropland fuel multiplier"
        );

        edge.target_fuel = 6;

        check(
            !model.evaluate(edge, weather).eligible,
            "Built-up target blocked"
        );

        edge.target_fuel = 7;

        check(
            !model.evaluate(edge, weather).eligible,
            "Water or snow target blocked"
        );

        edge = flatEdge();

        edge.source_fuel = 6;

        check(
            !model.evaluate(edge, weather).eligible,
            "Non-burnable source blocked"
        );

        edge = flatEdge();

        edge.target_valid = false;

        check(
            !model.evaluate(edge, weather).eligible,
            "Excluded target blocked"
        );

        edge = flatEdge();

        edge.source_valid = false;

        check(
            !model.evaluate(edge, weather).eligible,
            "Excluded source blocked"
        );

        edge = flatEdge();

        weather.relative_humidity = 20.0;

        check(
            model.evaluate(edge, weather).rate_ms
                > baseline.rate_ms,
            "Lower humidity increases proxy rate"
        );

        weather.relative_humidity = 90.0;

        check(
            model.evaluate(edge, weather).rate_ms
                < baseline.rate_ms,
            "Higher humidity decreases proxy rate"
        );

        weather = calmWeather();

        edge.row_offset = -1;

        const auto calm_diagonal =
            model.evaluate(edge, weather);

        check(
            !calm_diagonal.eligible,
            "Calm wind diagonal prohibited"
        );

        check(
            near(
                calm_diagonal.distance_m,
                std::sqrt(1800.0)
            ),
            "Correct diagonal distance"
        );

        weather.east_grid = 4.0;
        weather.north_grid = 4.0;

        const auto aligned =
            model.evaluate(edge, weather);

        check(
            aligned.eligible,
            "Wind-aligned diagonal permitted"
        );

        check(
            near(
                aligned.wind_along_ms,
                std::sqrt(32.0)
            ),
            "Correct diagonal wind projection"
        );

        edge.diagonal_corner_clear = false;

        check(
            !model.evaluate(edge, weather).eligible,
            "Diagonal corner barrier respected"
        );

        edge.diagonal_corner_clear = true;

        weather.east_grid = -4.0;
        weather.north_grid = -4.0;

        check(
            !model.evaluate(edge, weather).eligible,
            "Opposing diagonal wind rejected"
        );

        weather.east_grid = 0.1;
        weather.north_grid = 0.1;

        check(
            !model.evaluate(edge, weather).eligible,
            "Weak diagonal wind rejected"
        );

        weather.east_grid = 4.0;
        weather.north_grid = -4.0;

        check(
            !model.evaluate(edge, weather).eligible,
            "Perpendicular diagonal wind rejected"
        );

        weather.east_grid = 4.0;
        weather.north_grid = 0.0;

        check(
            model.evaluate(edge, weather).eligible,
            "Exact 45-degree boundary accepted"
        );

        edge.pixel_width = 20.0;
        edge.pixel_height = 30.0;

        check(
            near(
                model.evaluate(
                    edge, weather
                ).distance_m,
                std::hypot(20.0, 30.0)
            ),
            "Non-square pixel travel distance"
        );

        edge = flatEdge();

        weather.east_grid = 100.0;

        check(
            near(
                model.evaluate(
                    edge, weather
                ).rate_ms,
                1.0
            ),
            "Maximum spread rate enforced"
        );

        weather = calmWeather();

        edge.target_fuel = 255;

        rejects(
            [&] {
                model.evaluate(edge, weather);
            },
            "Unknown fuel rejected"
        );

        edge = flatEdge();

        edge.row_offset = 0;
        edge.col_offset = 0;

        rejects(
            [&] {
                model.evaluate(edge, weather);
            },
            "Zero displacement rejected"
        );

        edge = flatEdge();

        edge.pixel_width = 0.0;

        rejects(
            [&] {
                model.evaluate(edge, weather);
            },
            "Invalid cell size rejected"
        );

        edge = flatEdge();

        weather.relative_humidity = 110.0;

        rejects(
            [&] {
                model.evaluate(edge, weather);
            },
            "Invalid humidity rejected"
        );

        weather = calmWeather();

        weather.east_grid =
            std::numeric_limits<double>
                ::quiet_NaN();

        rejects(
            [&] {
                model.evaluate(edge, weather);
            },
            "Invalid wind rejected"
        );

        weather = calmWeather();

        edge.target_elevation =
            std::numeric_limits<double>
                ::quiet_NaN();

        rejects(
            [&] {
                model.evaluate(edge, weather);
            },
            "Invalid elevation rejected"
        );

        auto parameters = SpreadParameters{};

        parameters.reference_rate = -1.0;

        rejects(
            [&] {
                EnvironmentalSpread invalid(
                    parameters
                );
                (void)invalid;
            },
            "Invalid reference rate rejected"
        );

        parameters = SpreadParameters{};

        parameters.diagonal_maximum_angle = 120.0;

        rejects(
            [&] {
                EnvironmentalSpread invalid(
                    parameters
                );
                (void)invalid;
            },
            "Invalid diagonal angle rejected"
        );

        std::cout
            << "\nControlled checks passed: "
            << passed
            << "\nALL ENVIRONMENTAL SPREAD TESTS PASSED\n";

        return 0;

    } catch (const std::exception& error) {

        std::cerr
            << "ERROR: "
            << error.what()
            << '\n';

        return 1;
    }
}
