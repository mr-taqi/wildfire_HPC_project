#include "WeatherData.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <string>
#include <vector>

using wildfire::WeatherData;

namespace {

namespace fs = std::filesystem;

void check(
    bool condition,
    const std::string& message
) {

    if (!condition) {
        throw std::runtime_error(message);
    }

    std::cout << "[PASS] "
              << message << '\n';
}

template<class Function>
void rejects(
    Function function,
    const std::string& message
) {

    bool failed = false;

    try {
        function();
    } catch (const std::exception&) {
        failed = true;
    }

    check(failed, message);
}

template<typename T>
void writeLE(
    std::ostream& output,
    T value
) {

    unsigned char bytes[sizeof(T)];

    std::memcpy(
        bytes, &value, sizeof(T)
    );

    const std::uint16_t one = 1;

    unsigned char order[2];

    std::memcpy(order, &one, 2);

    if (order[0] != 1) {

        std::reverse(
            bytes,
            bytes + sizeof(T)
        );
    }

    output.write(
        reinterpret_cast<const char*>(bytes),
        sizeof(T)
    );
}

bool near(
    double first,
    double second,
    double tolerance = 1e-10
) {

    return std::abs(first - second)
        <= tolerance;
}

void makeFixture(
    const fs::path& path,
    const std::string& fault = ""
) {

    std::ofstream file(
        path,
        std::ios::binary | std::ios::trunc
    );

    if (!file) {
        throw std::runtime_error(
            "Cannot create weather test fixture"
        );
    }

    file.write(
        fault == "magic"
            ? "INVALID!"
            : "WFWTHR01",
        8
    );

    writeLE<std::uint32_t>(
        file, fault == "version" ? 2 : 1
    );

    // Simulation: 2 x 3.
    // Weather: 2 x 2.
    // Two hourly timestamps.
    // Three valid mapped simulation cells.

    for (std::uint32_t n : {
        2U, 3U, 2U, 2U, 2U, 3U
    }) {

        writeLE(file, n);
    }

    writeLE<std::int64_t>(file, 10000);

    writeLE<std::int64_t>(
        file,
        fault == "time" ? 10000 : 13600
    );

    // U component: asymmetric linear field.
    for (double value : {
        2., 4., 6., 8.,
        6., 8., 10., 12.
    }) {

        writeLE(
            file,
            fault == "nan"
                ? std::numeric_limits<
                    double
                >::quiet_NaN()
                : value
        );
    }

    // V component: constant 4 m/s.
    for (int i = 0; i < 8; ++i) {
        writeLE(file, 4.0);
    }

    // Temperature: constant 20 Celsius.
    for (int i = 0; i < 8; ++i) {
        writeLE(file, 293.15);
    }

    // Dewpoint: constant 10 Celsius.
    for (int i = 0; i < 8; ++i) {
        writeLE(file, 283.15);
    }

    // Three mapped cells.
    writeLE<std::uint32_t>(file, 0);

    writeLE<std::uint32_t>(
        file,
        fault == "duplicate" ? 0 : 2
    );

    writeLE<std::uint32_t>(
        file,
        fault == "cell" ? 6 : 5
    );

    for (int i = 0; i < 3; ++i) {

        writeLE<std::uint8_t>(
            file,
            fault == "node" ? 1 : 0
        );
    }

    // Longitude fractions.
    writeLE(file, 0.0F);

    writeLE(
        file,
        fault == "fraction" ? 1.5F : 0.5F
    );

    writeLE(file, 1.0F);

    // Latitude fractions.
    for (float value : {
        0.0F, 0.5F, 1.0F
    }) {
        writeLE(file, value);
    }

    // Rotation cosines.
    for (float value : {
        1.0F, 1.0F, 0.0F
    }) {
        writeLE(file, value);
    }

    // Rotation sines.
    writeLE(file, 0.0F);
    writeLE(file, 0.0F);

    writeLE(
        file,
        fault == "rotation" ? 2.0F : 1.0F
    );

    if (fault == "trailing") {
        file.put('x');
    }

    file.close();

    if (!file) {
        throw std::runtime_error(
            "Cannot finish fixture"
        );
    }

    if (fault == "truncated") {

        fs::resize_file(
            path,
            fs::file_size(path) - 1
        );
    }
}

} // namespace

int main() {

    try {

        const auto root =
            fs::current_path()
            / "weather_test_fixture";

        if (!fs::create_directory(root)) {

            throw std::runtime_error(
                "Weather test fixture already exists"
            );
        }

        struct Cleanup {

            fs::path path;

            ~Cleanup() {

                std::error_code error;

                fs::remove_all(path, error);
            }

        } cleanup{root};

        const auto file =
            root / "weather.bin";

        makeFixture(file);

        const auto data =
            WeatherData::load(file.string());

        check(
            data.rows() == 2
            && data.cols() == 3
            && data.weatherRows() == 2
            && data.weatherCols() == 2,
            "Binary dimensions loaded"
        );

        check(
            data.hours() == 2
            && data.mappedCells() == 3,
            "Weather counts loaded"
        );

        check(
            data.firstTimestamp() == 10000
            && data.lastTimestamp() == 13600,
            "Weather time limits"
        );

        check(
            data.hasMapping(0)
            && data.hasMapping(2)
            && data.hasMapping(5)
            && !data.hasMapping(1),
            "Mapped cell membership"
        );

        const auto first =
            data.snapshot(10000);

        const auto middle =
            data.snapshot(11800);

        const auto quarter =
            data.snapshot(10900);

        const auto last =
            data.snapshot(13600);

        check(
            middle.timestamp() == 11800,
            "Snapshot timestamp preserved"
        );

        check(
            near(data.sample(0, first).u10, 2.),
            "Northwestern weather node"
        );

        check(
            near(data.sample(5, first).u10, 8.),
            "Southeastern weather node"
        );

        check(
            near(data.sample(2, first).u10, 5.),
            "Bilinear interpolation"
        );

        check(
            near(data.sample(2, middle).u10, 7.),
            "Combined half-hour interpolation"
        );

        check(
            near(data.sample(2, quarter).u10, 6.),
            "Combined quarter-hour interpolation"
        );

        check(
            near(data.sample(2, last).u10, 9.),
            "Exact final-hour interpolation"
        );

        const auto local =
            data.sample(2, first);

        check(
            near(local.v10, 4.),
            "Constant weather field preserved"
        );

        check(
            near(local.temperature_c, 20.),
            "Kelvin-to-Celsius conversion"
        );

        check(
            local.relative_humidity > 52.
            && local.relative_humidity < 53.,
            "Relative humidity calculation"
        );

        check(
            near(local.wind_speed, std::sqrt(41.)),
            "Wind speed calculation"
        );

        const auto rotated =
            data.sample(5, first);

        check(
            near(rotated.east_grid, 4.)
            && near(rotated.north_grid, -8.),
            "Wind rotation direction"
        );

        check(
            near(
                std::hypot(
                    rotated.east_grid,
                    rotated.north_grid
                ),
                rotated.wind_speed
            ),
            "Wind rotation preserves magnitude"
        );

        check(
            data.mappedCellAt(1) == 2
            && near(
                data.sampleMapped(1, first).u10,
                local.u10
            ),
            "Direct mapped-position evaluation"
        );

        rejects(
            [&] { data.snapshot(9999); },
            "Time before coverage rejected"
        );

        rejects(
            [&] { data.snapshot(13601); },
            "Time after coverage rejected"
        );

        rejects(
            [&] { data.sample(1, first); },
            "Excluded cell rejected"
        );

        rejects(
            [&] { data.sampleMapped(3, first); },
            "Invalid mapping position rejected"
        );

        const auto another =
            WeatherData::load(file.string());

        rejects(
            [&] {

                another.sample(0, first);
            },
            "Foreign weather snapshot rejected"
        );

        for (const std::string fault : {

            "magic",
            "version",
            "time",
            "nan",
            "duplicate",
            "cell",
            "node",
            "fraction",
            "rotation",
            "trailing",
            "truncated"

        }) {

            makeFixture(file, fault);

            rejects(
                [&] {

                    WeatherData::load(
                        file.string()
                    );
                },
                "Invalid binary rejected: " + fault
            );
        }

        rejects(
            [&] {

                WeatherData::load(
                    (root / "missing.bin").string()
                );
            },
            "Missing binary rejected"
        );

        std::cout
            << "\nALL WEATHER DATA TESTS PASSED\n";

        return 0;

    } catch (const std::exception& error) {

        std::cerr
            << "ERROR: "
            << error.what()
            << '\n';

        return 1;
    }
}
