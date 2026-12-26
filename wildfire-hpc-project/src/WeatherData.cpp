#include "WeatherData.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstring>
#include <fstream>
#include <limits>
#include <stdexcept>
#include <type_traits>

namespace wildfire {

namespace {

void require(
    bool condition,
    const char* message
) {
    if (!condition) {
        throw std::runtime_error(message);
    }
}

static_assert(sizeof(float) == 4);
static_assert(sizeof(double) == 8);

static_assert(
    std::numeric_limits<float>::is_iec559
);

static_assert(
    std::numeric_limits<double>::is_iec559
);

bool littleEndianHost() {

    const std::uint16_t value = 1;

    unsigned char bytes[2];

    std::memcpy(bytes, &value, 2);

    return bytes[0] == 1;
}

void readExact(
    std::istream& input,
    void* destination,
    std::size_t bytes
) {

    require(
        bytes <= static_cast<std::size_t>(
            std::numeric_limits<
                std::streamsize
            >::max()
        ),
        "Read exceeds stream size range"
    );

    input.read(
        static_cast<char*>(destination),
        static_cast<std::streamsize>(bytes)
    );

    require(
        static_cast<bool>(input),
        "Incomplete weather binary read"
    );
}

template<typename T>
void decodeEndian(T& value) {

    static_assert(
        std::is_arithmetic<T>::value
    );

    if constexpr (sizeof(T) > 1) {

        if (!littleEndianHost()) {

            auto* bytes =
                reinterpret_cast<
                    unsigned char*
                >(&value);

            std::reverse(
                bytes,
                bytes + sizeof(T)
            );
        }
    }
}

template<typename T>
T readScalar(std::istream& input) {

    T value{};

    readExact(
        input,
        &value,
        sizeof(T)
    );

    decodeEndian(value);

    return value;
}

template<typename T>
std::vector<T> readArray(
    std::istream& input,
    std::size_t count
) {

    require(
        count <=
        std::numeric_limits<std::size_t>::max()
            / sizeof(T),
        "Weather array size overflow"
    );

    std::vector<T> values(count);

    readExact(
        input,
        values.data(),
        count * sizeof(T)
    );

    if constexpr (sizeof(T) > 1) {

        if (!littleEndianHost()) {

            for (auto& value : values) {

                decodeEndian(value);
            }
        }
    }

    return values;
}

double saturationPressure(
    double temperature_c
) {

    return 6.112 * std::exp(
        17.62 * temperature_c /
        (243.12 + temperature_c)
    );
}

} // namespace

WeatherData WeatherData::load(
    const std::string& path
) {

    std::ifstream input(
        path,
        std::ios::binary | std::ios::ate
    );

    require(
        input.is_open(),
        "Cannot open weather binary"
    );

    const auto end = input.tellg();

    require(
        end >= std::streampos(36),
        "Weather binary header incomplete"
    );

    const auto file_size =
        static_cast<std::uint64_t>(
            static_cast<std::streamoff>(end)
        );

    input.seekg(0, std::ios::beg);

    std::array<char, 8> magic{};

    readExact(
        input,
        magic.data(),
        magic.size()
    );

    require(
        std::string(
            magic.data(), magic.size()
        ) == "WFWTHR01",
        "Incorrect weather file signature"
    );

    const auto version =
        readScalar<std::uint32_t>(input);

    require(
        version == 1,
        "Unsupported weather binary version"
    );

    WeatherData result;

    result.rows_ =
        readScalar<std::uint32_t>(input);

    result.cols_ =
        readScalar<std::uint32_t>(input);

    result.weather_rows_ =
        readScalar<std::uint32_t>(input);

    result.weather_cols_ =
        readScalar<std::uint32_t>(input);

    const auto hours =
        readScalar<std::uint32_t>(input);

    const auto count =
        readScalar<std::uint32_t>(input);

    require(
        result.rows_ > 0
        && result.cols_ > 0,
        "Invalid simulation dimensions"
    );

    require(
        result.weather_rows_ >= 2
        && result.weather_cols_ >= 2,
        "Invalid weather dimensions"
    );

    const std::uint64_t grid_size =
        static_cast<std::uint64_t>(
            result.rows_
        ) * result.cols_;

    const std::uint64_t nodes =
        static_cast<std::uint64_t>(
            result.weather_rows_
        ) * result.weather_cols_;

    require(
        grid_size <=
        std::numeric_limits<
            std::uint32_t
        >::max(),
        "Simulation grid exceeds index range"
    );

    require(
        nodes <= 256,
        "Weather node index exceeds v1 format"
    );

    require(
        hours >= 2,
        "Insufficient weather timestamps"
    );

    require(
        count > 0 && count <= grid_size,
        "Invalid mapped cell count"
    );

    const std::uint64_t samples =
        static_cast<std::uint64_t>(hours)
        * nodes;

    const std::uint64_t expected_size =
        36ULL
        + 8ULL * hours
        + 32ULL * samples
        + 21ULL * count;

    require(
        expected_size == file_size,
        "Weather binary size mismatch"
    );

    require(
        samples <=
        std::numeric_limits<
            std::size_t
        >::max() / sizeof(double),
        "Weather sample count exceeds address space"
    );

    result.times_ =
        readArray<std::int64_t>(
            input, hours
        );

    for (
        std::size_t i = 1;
        i < result.times_.size();
        ++i
    ) {

        const auto previous =
            result.times_[i - 1];

        require(
            previous <=
            std::numeric_limits<
                std::int64_t
            >::max() - 3600,
            "Weather timestamp overflow"
        );

        require(
            result.times_[i]
                == previous + 3600,
            "Weather timestamps not hourly"
        );
    }

    for (
        std::size_t variable = 0;
        variable < result.weather_.size();
        ++variable
    ) {

        auto& field =
            result.weather_[variable];

        field = readArray<double>(
            input,
            static_cast<std::size_t>(samples)
        );

        for (double value : field) {

            require(
                std::isfinite(value),
                "Invalid numerical weather value"
            );

            if (variable >= 2) {

                require(
                    value >= 150.0
                    && value <= 350.0,
                    "Temperature outside accepted input range"
                );
            }
        }
    }

    result.cells_ =
        readArray<std::uint32_t>(
            input, count
        );

    result.nw_ =
        readArray<std::uint8_t>(
            input, count
        );

    result.fx_ =
        readArray<float>(input, count);

    result.fy_ =
        readArray<float>(input, count);

    result.cosine_ =
        readArray<float>(input, count);

    result.sine_ =
        readArray<float>(input, count);

    require(
        input.peek() ==
        std::char_traits<char>::eof(),
        "Unexpected trailing weather bytes"
    );

    for (
        std::size_t i = 0;
        i < result.cells_.size();
        ++i
    ) {

        require(
            result.cells_[i] < grid_size,
            "Weather cell index out of range"
        );

        if (i > 0) {

            require(
                result.cells_[i] >
                result.cells_[i - 1],
                "Weather cell indices not unique and sorted"
            );
        }

        const auto nw = result.nw_[i];

        require(
            nw / result.weather_cols_
                < result.weather_rows_ - 1
            && nw % result.weather_cols_
                < result.weather_cols_ - 1,
            "Invalid weather neighbour index"
        );

        const double fx = result.fx_[i];
        const double fy = result.fy_[i];

        require(
            fx >= 0.0 && fx <= 1.0
            && fy >= 0.0 && fy <= 1.0,
            "Invalid weather interpolation fraction"
        );

        const double co = result.cosine_[i];
        const double si = result.sine_[i];

        require(
            std::isfinite(co)
            && std::isfinite(si)
            && std::abs(
                co * co + si * si - 1.0
            ) <= 2e-6,
            "Invalid weather rotation basis"
        );
    }

    return result;
}

std::size_t WeatherData::rows() const noexcept {
    return rows_;
}

std::size_t WeatherData::cols() const noexcept {
    return cols_;
}

std::size_t WeatherData::weatherRows()
    const noexcept {

    return weather_rows_;
}

std::size_t WeatherData::weatherCols()
    const noexcept {

    return weather_cols_;
}

std::size_t WeatherData::hours()
    const noexcept {

    return times_.size();
}

std::size_t WeatherData::mappedCells()
    const noexcept {

    return cells_.size();
}

std::int64_t WeatherData::firstTimestamp()
    const {

    return times_.at(0);
}

std::int64_t WeatherData::lastTimestamp()
    const {

    require(
        !times_.empty(),
        "Weather time axis unavailable"
    );

    return times_.back();
}

bool WeatherData::hasMapping(
    std::uint32_t cell
) const noexcept {

    return std::binary_search(
        cells_.begin(),
        cells_.end(),
        cell
    );
}

std::uint32_t WeatherData::mappedCellAt(
    std::size_t position
) const {

    return cells_.at(position);
}

WeatherData::Snapshot WeatherData::snapshot(
    std::int64_t timestamp
) const {

    require(
        !times_.empty()
        && timestamp >= times_.front()
        && timestamp <= times_.back(),
        "Requested weather time outside coverage"
    );

    const auto upper = std::lower_bound(
        times_.begin(),
        times_.end(),
        timestamp
    );

    const auto hi =
        static_cast<std::size_t>(
            upper - times_.begin()
        );

    const auto lo =
        *upper == timestamp ? hi : hi - 1;

    const double alpha =
        lo == hi
        ? 0.0
        : static_cast<double>(
            timestamp - times_[lo]
        ) / static_cast<double>(
            times_[hi] - times_[lo]
        );

    const std::size_t nodes =
        static_cast<std::size_t>(
            weather_rows_
        ) * weather_cols_;

    Snapshot result;

    result.owner_ = this;
    result.timestamp_ = timestamp;

    for (
        std::size_t v = 0;
        v < weather_.size();
        ++v
    ) {

        auto& output = result.fields_[v];

        output.resize(nodes);

        for (
            std::size_t i = 0;
            i < nodes;
            ++i
        ) {

            const double first =
                weather_[v][lo * nodes + i];

            const double second =
                weather_[v][hi * nodes + i];

            output[i] =
                (1.0 - alpha) * first
                + alpha * second;
        }
    }

    return result;
}

LocalWeather WeatherData::sample(
    std::uint32_t cell,
    const Snapshot& weather
) const {

    const auto position =
        std::lower_bound(
            cells_.begin(),
            cells_.end(),
            cell
        );

    require(
        position != cells_.end()
        && *position == cell,
        "Simulation cell has no weather mapping"
    );

    return sampleMapped(
        static_cast<std::size_t>(
            position - cells_.begin()
        ),
        weather
    );
}

LocalWeather WeatherData::sampleMapped(
    std::size_t position,
    const Snapshot& weather
) const {

    require(
        position < cells_.size(),
        "Weather mapping position out of range"
    );

    require(
        weather.owner_ == this,
        "Weather snapshot belongs to another dataset"
    );

    const auto nw =
        static_cast<std::size_t>(
            nw_[position]
        );

    const auto stride =
        static_cast<std::size_t>(
            weather_cols_
        );

    const double fx = fx_[position];
    const double fy = fy_[position];

    const auto interpolate =
        [&](std::size_t variable) {

            const auto& field =
                weather.fields_[variable];

            const double north =
                (1.0 - fx) * field[nw]
                + fx * field[nw + 1];

            const double south =
                (1.0 - fx) * field[nw + stride]
                + fx * field[nw + stride + 1];

            return
                (1.0 - fy) * north
                + fy * south;
        };

    LocalWeather local{};

    local.u10 = interpolate(0);
    local.v10 = interpolate(1);

    local.temperature_k = interpolate(2);
    local.dewpoint_k = interpolate(3);

    const double co = cosine_[position];
    const double si = sine_[position];

    local.east_grid =
        local.u10 * co + local.v10 * si;

    local.north_grid =
        -local.u10 * si + local.v10 * co;

    local.wind_speed = std::hypot(
        local.u10,
        local.v10
    );

    local.temperature_c =
        local.temperature_k - 273.15;

    const double dewpoint_c =
        local.dewpoint_k - 273.15;

    local.relative_humidity =
        100.0
        * saturationPressure(dewpoint_c)
        / saturationPressure(
            local.temperature_c
        );

    return local;
}

} // namespace wildfire
