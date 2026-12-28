#pragma once

#include <array>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <limits>
#include <stdexcept>

namespace wildfire {

constexpr std::uint64_t portable_header_bytes = 40;

struct PortableGridHeader {

    std::uint64_t rows;
    std::uint64_t cols;

    double pixel_width;
    double pixel_height;

    std::uint64_t cells() const noexcept {

        return rows * cols;
    }

    std::uint64_t fileBytes() const noexcept {

        return portable_header_bytes + 10 * cells();
    }
};

inline void portableRequire(
    bool condition,
    const char* message
) {

    if (!condition) {

        throw std::runtime_error(message);
    }
}

inline void validatePortableHost() {

    static_assert(sizeof(double) == 8);

    static_assert(
        std::numeric_limits<double>::is_iec559
    );

    const std::uint16_t value = 1;

    portableRequire(
        *reinterpret_cast<const unsigned char*>(&value)
            == 1,
        "Portable grid requires a little-endian host"
    );
}

inline void validatePortableHeader(
    const PortableGridHeader& header
) {

    portableRequire(
        header.rows > 0 &&
        header.cols > 0,
        "Invalid portable grid dimensions"
    );

    portableRequire(
        header.rows <=
            std::numeric_limits<std::uint32_t>::max()
                / header.cols,
        "Portable grid exceeds supported index range"
    );

    portableRequire(
        std::isfinite(header.pixel_width) &&
        header.pixel_width > 0.0 &&
        std::isfinite(header.pixel_height) &&
        header.pixel_height > 0.0,
        "Invalid portable grid pixel dimensions"
    );
}

template<typename T>
inline void writePortableScalar(
    std::ostream& output,
    const T& value
) {

    output.write(
        reinterpret_cast<const char*>(&value),
        sizeof(T)
    );

    portableRequire(
        static_cast<bool>(output),
        "Portable grid write failed"
    );
}

template<typename T>
inline T readPortableScalar(
    std::istream& input
) {

    T value{};

    input.read(
        reinterpret_cast<char*>(&value),
        sizeof(T)
    );

    portableRequire(
        static_cast<bool>(input),
        "Portable grid read failed"
    );

    return value;
}

inline void writePortableHeader(
    std::ostream& output,
    const PortableGridHeader& header
) {

    validatePortableHost();

    validatePortableHeader(header);

    output.write("WFGRID01", 8);

    writePortableScalar(output, header.rows);
    writePortableScalar(output, header.cols);

    writePortableScalar(output, header.pixel_width);
    writePortableScalar(output, header.pixel_height);
}

inline PortableGridHeader readPortableHeader(
    std::ifstream& input
) {

    validatePortableHost();

    input.seekg(0, std::ios::end);

    const auto size = input.tellg();

    portableRequire(
        size >= std::streampos(portable_header_bytes),
        "Portable grid header incomplete"
    );

    input.seekg(0, std::ios::beg);

    std::array<char, 8> magic{};

    input.read(magic.data(), magic.size());

    const std::array<char, 8> expected = {
        'W', 'F', 'G', 'R', 'I', 'D', '0', '1'
    };

    portableRequire(
        magic == expected,
        "Invalid portable grid signature"
    );

    PortableGridHeader header{

        readPortableScalar<std::uint64_t>(input),
        readPortableScalar<std::uint64_t>(input),

        readPortableScalar<double>(input),
        readPortableScalar<double>(input)
    };

    validatePortableHeader(header);

    portableRequire(
        static_cast<std::uint64_t>(
            static_cast<std::streamoff>(size)
        ) == header.fileBytes(),
        "Portable grid file size mismatch"
    );

    return header;
}

template<typename T>
inline void readPortableArray(
    std::ifstream& input,
    std::uint64_t offset,
    T* destination,
    std::size_t count
) {

    portableRequire(
        count <=
            static_cast<std::size_t>(
                std::numeric_limits<
                    std::streamsize
                >::max()
            ) / sizeof(T),
        "Portable array read exceeds supported size"
    );

    input.seekg(
        static_cast<std::streamoff>(offset),
        std::ios::beg
    );

    input.read(
        reinterpret_cast<char*>(destination),
        static_cast<std::streamsize>(
            count * sizeof(T)
        )
    );

    portableRequire(
        static_cast<bool>(input),
        "Portable array read failed"
    );
}

} // namespace wildfire
