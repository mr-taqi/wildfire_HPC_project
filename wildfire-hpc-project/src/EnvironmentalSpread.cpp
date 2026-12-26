#include "EnvironmentalSpread.hpp"

#include <algorithm>
#include <cmath>
#include <stdexcept>

namespace wildfire {

namespace {

void require(
    bool condition,
    const char* message
) {

    if (!condition) {
        throw std::invalid_argument(message);
    }
}

constexpr double pi =
    3.14159265358979323846;

double safeExp(double exponent) {

    // Bounded engineering exponent to prevent
    // overflow and extreme numerical multipliers.
    return std::exp(
        std::clamp(exponent, -10.0, 10.0)
    );
}

} // namespace

EnvironmentalSpread::EnvironmentalSpread(
    SpreadParameters parameters
) : parameters_(parameters) {

    const auto& p = parameters_;

    require(
        std::isfinite(p.reference_rate)
        && p.reference_rate > 0.0,
        "Invalid reference spread rate"
    );

    require(
        std::isfinite(p.maximum_rate)
        && p.maximum_rate >= p.reference_rate,
        "Invalid maximum spread rate"
    );

    require(
        std::isfinite(p.wind_coefficient)
        && p.wind_coefficient >= 0.0,
        "Invalid wind coefficient"
    );

    require(
        std::isfinite(p.slope_coefficient)
        && p.slope_coefficient >= 0.0,
        "Invalid slope coefficient"
    );

    require(
        std::isfinite(p.humidity_coefficient)
        && p.humidity_coefficient >= 0.0,
        "Invalid humidity coefficient"
    );

    require(
        std::isfinite(p.reference_humidity)
        && p.reference_humidity >= 0.0
        && p.reference_humidity <= 100.0,
        "Invalid reference humidity"
    );

    require(
        std::isfinite(p.diagonal_minimum_wind)
        && p.diagonal_minimum_wind > 0.0,
        "Invalid diagonal wind threshold"
    );

    require(
        std::isfinite(p.diagonal_maximum_angle)
        && p.diagonal_maximum_angle >= 0.0
        && p.diagonal_maximum_angle <= 90.0,
        "Invalid diagonal alignment angle"
    );
}

double EnvironmentalSpread::fuelFactor(
    std::uint8_t fuel
) {

    // Frozen provisional configuration:
    // configs/fuel_classes.yaml

    switch (fuel) {

        case 0: return 0.0;
        case 1: return 1.0;
        case 2: return 1.2;
        case 3: return 1.1;
        case 4: return 0.6;
        case 5: return 0.2;
        case 6: return 0.0;
        case 7: return 0.0;
        case 8: return 0.3;
        case 9: return 0.8;
        case 10: return 0.4;

        default:

            throw std::invalid_argument(
                "Unknown fuel class"
            );
    }
}

const SpreadParameters&
EnvironmentalSpread::parameters()
    const noexcept {

    return parameters_;
}

SpreadResult EnvironmentalSpread::evaluate(
    const SpreadEdge& edge,
    const LocalWeather& weather
) const {

    SpreadResult result;

    const int dr = edge.row_offset;
    const int dc = edge.col_offset;

    require(
        dr >= -1 && dr <= 1
        && dc >= -1 && dc <= 1
        && (dr != 0 || dc != 0),
        "Invalid neighbouring displacement"
    );

    require(
        std::isfinite(edge.pixel_width)
        && edge.pixel_width > 0.0
        && std::isfinite(edge.pixel_height)
        && edge.pixel_height > 0.0,
        "Invalid cell dimensions"
    );

    const double east =
        dc * edge.pixel_width;

    const double north =
        -dr * edge.pixel_height;

    result.distance_m =
        std::hypot(east, north);

    if (!edge.source_valid
        || !edge.target_valid) {

        return result;
    }

    const double source_factor =
        fuelFactor(edge.source_fuel);

    const double target_factor =
        fuelFactor(edge.target_fuel);

    if (source_factor == 0.0
        || target_factor == 0.0) {

        return result;
    }

    require(
        std::isfinite(edge.source_elevation)
        && std::isfinite(edge.target_elevation),
        "Invalid elevation input"
    );

    require(
        std::isfinite(weather.east_grid)
        && std::isfinite(weather.north_grid),
        "Invalid wind vector"
    );

    require(
        std::isfinite(
            weather.relative_humidity
        )
        && weather.relative_humidity >= 0.0
        && weather.relative_humidity <= 100.0,
        "Invalid relative humidity"
    );

    const double unit_east =
        east / result.distance_m;

    const double unit_north =
        north / result.distance_m;

    result.wind_along_ms =
        weather.east_grid * unit_east
        + weather.north_grid * unit_north;

    result.terrain_gradient =
        (edge.target_elevation
        - edge.source_elevation)
        / result.distance_m;

    const bool diagonal =
        dr != 0 && dc != 0;

    const auto& p = parameters_;

    if (diagonal) {

        if (!edge.diagonal_corner_clear) {

            return result;
        }

        const double wind_speed =
            std::hypot(
                weather.east_grid,
                weather.north_grid
            );

        if (wind_speed
            < p.diagonal_minimum_wind) {

            return result;
        }

        const double alignment =
            result.wind_along_ms / wind_speed;

        const double minimum_alignment =
            std::cos(
                p.diagonal_maximum_angle
                * pi / 180.0
            );

        if (result.wind_along_ms <= 0.0
            || alignment + 1e-12
                < minimum_alignment) {

            return result;
        }
    }

    // Target fuel determines the rate at which
    // the candidate receiving cell is traversed.

    result.fuel_factor = target_factor;

    result.wind_factor = safeExp(
        p.wind_coefficient
        * result.wind_along_ms
    );

    result.slope_factor = safeExp(
        p.slope_coefficient
        * result.terrain_gradient
    );

    result.humidity_factor = safeExp(
        p.humidity_coefficient
        * (
            p.reference_humidity
            - weather.relative_humidity
        ) / 100.0
    );

    const double raw_rate =
        p.reference_rate
        * result.fuel_factor
        * result.wind_factor
        * result.slope_factor
        * result.humidity_factor;

    result.rate_ms = std::min(
        p.maximum_rate,
        raw_rate
    );

    result.eligible = true;

    return result;
}

} // namespace wildfire
