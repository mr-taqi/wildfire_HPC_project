#pragma once

#include "WeatherData.hpp"

#include <cstdint>

namespace wildfire {

struct SpreadParameters {

    double reference_rate = 0.10;

    double wind_coefficient = 0.15;

    double slope_coefficient = 2.0;

    double humidity_coefficient = 1.0;

    double reference_humidity = 50.0;

    double maximum_rate = 1.0;

    double diagonal_minimum_wind = 1.0;

    double diagonal_maximum_angle = 45.0;
};

struct SpreadEdge {

    int row_offset;

    int col_offset;

    double pixel_width;

    double pixel_height;

    double source_elevation;

    double target_elevation;

    std::uint8_t source_fuel;

    std::uint8_t target_fuel;

    bool source_valid;

    bool target_valid;

    // Both intermediate cardinal cells must
    // be traversable for diagonal propagation.
    bool diagonal_corner_clear;
};

struct SpreadResult {

    bool eligible = false;

    double distance_m = 0.0;

    double wind_along_ms = 0.0;

    double terrain_gradient = 0.0;

    double fuel_factor = 0.0;

    double wind_factor = 1.0;

    double slope_factor = 1.0;

    double humidity_factor = 1.0;

    double rate_ms = 0.0;
};

class EnvironmentalSpread {

public:

    explicit EnvironmentalSpread(
        SpreadParameters parameters
    );

    static double fuelFactor(
        std::uint8_t fuel
    );

    SpreadResult evaluate(
        const SpreadEdge& edge,
        const LocalWeather& weather
    ) const;

    const SpreadParameters& parameters()
        const noexcept;

private:

    SpreadParameters parameters_;
};

} // namespace wildfire
