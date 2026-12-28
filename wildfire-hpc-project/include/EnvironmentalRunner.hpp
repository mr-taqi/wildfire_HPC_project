#pragma once

#include "EnvironmentalSpread.hpp"
#include "FireState.hpp"

#include <cstddef>
#include <cstdint>
#include <functional>
#include <vector>

namespace wildfire {

struct EnvironmentalCell {

    double elevation_m;

    std::uint8_t fuel;
};

struct EnvironmentalStepResult {

    std::size_t timestep;

    double elapsed_seconds;

    std::size_t newly_ignited;
};

class EnvironmentalRunner {

public:

    using WeatherProvider =
        std::function<LocalWeather(
            std::uint32_t
        )>;

    EnvironmentalRunner(
        std::size_t rows,
        std::size_t cols,
        double pixel_width,
        double pixel_height,
        double timestep_seconds,
        std::vector<EnvironmentalCell> environment,
        SpreadParameters parameters
    );

    EnvironmentalStepResult step(
        FireState& fire,
        const WeatherProvider& weather,
        bool parallel = false
    );

    double timestepSeconds() const noexcept;

    double elapsedSeconds() const noexcept;

    double arrivalSeconds(
        const FireState& fire,
        std::ptrdiff_t row,
        std::ptrdiff_t col
    ) const;

    double progressAt(
        std::size_t target,
        std::size_t direction
    ) const;

private:

    std::size_t rows_;
    std::size_t cols_;

    double pixel_width_;
    double pixel_height_;
    double timestep_seconds_;

    std::size_t completed_steps_ = 0;

    std::vector<EnvironmentalCell> environment_;

    EnvironmentalSpread spread_;

    // Eight independent incoming edge distances
    // for each target simulation cell.
    std::vector<double> progress_;
};

} // namespace wildfire
