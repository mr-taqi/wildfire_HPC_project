#pragma once

#include <array>
#include <cstddef>
#include <cstdint>
#include <string>
#include <vector>

namespace wildfire {

struct LocalWeather {

    double u10;
    double v10;

    double temperature_k;
    double dewpoint_k;

    double east_grid;
    double north_grid;

    double wind_speed;
    double temperature_c;
    double relative_humidity;
};

class WeatherData {

public:

    class Snapshot {

    public:

        std::int64_t timestamp() const noexcept {
            return timestamp_;
        }

    private:

        friend class WeatherData;

        Snapshot() = default;

        const WeatherData* owner_ = nullptr;

        std::int64_t timestamp_ = 0;

        std::array<
            std::vector<double>, 4
        > fields_;
    };

    static WeatherData load(
        const std::string& path
    );

    std::size_t rows() const noexcept;
    std::size_t cols() const noexcept;

    std::size_t weatherRows() const noexcept;
    std::size_t weatherCols() const noexcept;

    std::size_t hours() const noexcept;
    std::size_t mappedCells() const noexcept;

    std::int64_t firstTimestamp() const;
    std::int64_t lastTimestamp() const;

    bool hasMapping(
        std::uint32_t cell
    ) const noexcept;

    std::uint32_t mappedCellAt(
        std::size_t position
    ) const;

    Snapshot snapshot(
        std::int64_t timestamp
    ) const;

    LocalWeather sample(
        std::uint32_t cell,
        const Snapshot& weather
    ) const;

    LocalWeather sampleMapped(
        std::size_t position,
        const Snapshot& weather
    ) const;

private:

    std::uint32_t rows_ = 0;
    std::uint32_t cols_ = 0;

    std::uint32_t weather_rows_ = 0;
    std::uint32_t weather_cols_ = 0;

    std::vector<std::int64_t> times_;

    std::array<
        std::vector<double>, 4
    > weather_;

    std::vector<std::uint32_t> cells_;
    std::vector<std::uint8_t> nw_;

    std::vector<float> fx_;
    std::vector<float> fy_;

    std::vector<float> cosine_;
    std::vector<float> sine_;
};

} // namespace wildfire
