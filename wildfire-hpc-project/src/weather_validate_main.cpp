#include "WeatherData.hpp"

#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <limits>
#include <set>
#include <sstream>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

namespace {

void require(
    bool condition,
    const std::string& message
) {

    if (!condition) {
        throw std::runtime_error(message);
    }
}

std::vector<std::string> split(
    const std::string& line
) {

    std::stringstream stream(line);

    std::vector<std::string> fields;

    std::string token;

    while (
        std::getline(stream, token, ',')
    ) {

        fields.push_back(token);
    }

    return fields;
}

double number(
    const std::string& text
) {

    std::size_t used = 0;

    const double value =
        std::stod(text, &used);

    require(
        used == text.size()
        && std::isfinite(value),
        "Invalid reference numeric value"
    );

    return value;
}

std::int64_t integer(
    const std::string& text
) {

    std::size_t used = 0;

    const auto value =
        std::stoll(text, &used);

    require(
        used == text.size(),
        "Invalid reference integer"
    );

    return value;
}

} // namespace

int main(int argc, char* argv[]) {

    try {

        require(
            argc == 3,
            "Usage: wildfire_weather_validate "
            "<weather.bin> <reference.csv>"
        );

        using Clock =
            std::chrono::steady_clock;

        const auto start = Clock::now();

        const auto weather =
            wildfire::WeatherData::load(
                argv[1]
            );

        const auto loaded = Clock::now();

        require(
            weather.rows() == 2456
            && weather.cols() == 3782
            && weather.weatherRows() == 6
            && weather.weatherCols() == 8
            && weather.hours() == 384
            && weather.mappedCells() == 4775972,
            "Unexpected Nainital weather dimensions"
        );

        require(
            weather.firstTimestamp()
                == 1713571200
            && weather.lastTimestamp()
                == 1714950000,
            "Unexpected historical time coverage"
        );

        std::cout
            << "========== WEATHER BINARY ==========\n"
            << "Simulation rows: "
            << weather.rows() << '\n'
            << "Simulation columns: "
            << weather.cols() << '\n'
            << "Weather hours: "
            << weather.hours() << '\n'
            << "Mapped cells: "
            << weather.mappedCells() << '\n'
            << "Load and validation seconds: "
            << std::chrono::duration<double>(
                loaded - start
            ).count() << '\n';

        std::ifstream input(argv[2]);

        require(
            input.is_open(),
            "Cannot open weather reference CSV"
        );

        std::string line;

        require(
            static_cast<bool>(
                std::getline(input, line)
            ),
            "Empty reference CSV"
        );

        require(
            line ==
            "cell_index,epoch_seconds,"
            "u10_ms,v10_ms,temperature_k,"
            "dewpoint_k,wind_east_grid_ms,"
            "wind_north_grid_ms,wind_speed_ms,"
            "temperature_c,relative_humidity_pct",
            "Unexpected reference CSV header"
        );

        const std::array<
            std::string, 9
        > names = {

            "u10",
            "v10",
            "temperature_k",
            "dewpoint_k",
            "east_grid",
            "north_grid",
            "wind_speed",
            "temperature_c",
            "relative_humidity"
        };

        std::array<double, 9> errors{};

        constexpr double tolerance = 1e-9;

        std::size_t count = 0;

        std::set<std::uint32_t> cells;

        std::set<std::int64_t> timestamps;

        std::set<
            std::pair<
                std::uint32_t,
                std::int64_t
            >
        > records;

        auto snapshot =
            weather.snapshot(
                weather.firstTimestamp()
            );

        while (
            std::getline(input, line)
        ) {

            const auto fields = split(line);

            require(
                fields.size() == 11,
                "Invalid reference column count"
            );

            const auto raw_cell =
                integer(fields[0]);

            require(
                raw_cell >= 0
                && raw_cell <=
                    std::numeric_limits<
                        std::uint32_t
                    >::max(),
                "Invalid reference cell index"
            );

            const auto cell =
                static_cast<std::uint32_t>(
                    raw_cell
                );

            const auto timestamp =
                integer(fields[1]);

            require(
                records.emplace(
                    cell, timestamp
                ).second,
                "Duplicate weather reference record"
            );

            cells.insert(cell);
            timestamps.insert(timestamp);

            if (
                snapshot.timestamp()
                    != timestamp
            ) {

                snapshot =
                    weather.snapshot(timestamp);
            }

            const auto local =
                weather.sample(
                    cell, snapshot
                );

            const std::array<
                double, 9
            > values = {

                local.u10,
                local.v10,
                local.temperature_k,
                local.dewpoint_k,
                local.east_grid,
                local.north_grid,
                local.wind_speed,
                local.temperature_c,
                local.relative_humidity
            };

            for (
                std::size_t i = 0;
                i < values.size();
                ++i
            ) {

                const double expected =
                    number(fields[i + 2]);

                const double error =
                    std::abs(
                        values[i] - expected
                    );

                require(
                    std::isfinite(values[i])
                    && error <= tolerance,
                    "Reference mismatch: "
                        + names[i]
                        + ", cell "
                        + std::to_string(cell)
                        + ", time "
                        + std::to_string(timestamp)
                );

                errors[i] =
                    std::max(errors[i], error);
            }

            ++count;
        }

        require(
            input.eof(),
            "Reference CSV read failed"
        );

        require(
            count == 1099
            && cells.size() == 157
            && timestamps.size() == 7,
            "Incomplete historical reference coverage"
        );

        const std::set<
            std::int64_t
        > expected_times = {

            1713571200,
            1714122000,
            1714122900,
            1714123800,
            1714125600,
            1714519800,
            1714950000
        };

        require(
            timestamps == expected_times,
            "Unexpected reference timestamps"
        );

        std::cout
            << "\n========== PYTHON-C++ COMPARISON ==========\n"
            << std::scientific
            << std::setprecision(12);

        for (
            std::size_t i = 0;
            i < names.size();
            ++i
        ) {

            std::cout
                << names[i]
                << " | Maximum absolute error: "
                << errors[i]
                << '\n';
        }

        std::cout
            << std::defaultfloat
            << "\nReference cells: "
            << cells.size()
            << "\nReference timestamps: "
            << timestamps.size()
            << "\nReference records: "
            << count
            << "\nNumerical comparisons: "
            << count * names.size()
            << "\nMismatches: 0\n"
            << "\nHISTORICAL WEATHER VALIDATION PASSED\n";

        return 0;

    } catch (const std::exception& error) {

        std::cerr
            << "ERROR: "
            << error.what()
            << '\n';

        return 1;
    }
}
