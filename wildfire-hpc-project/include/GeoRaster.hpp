#pragma once

#include <array>
#include <cstddef>
#include <cstdint>
#include <optional>
#include <string>
#include <vector>

namespace wildfire {

struct RasterMetadata {
    std::size_t rows = 0;
    std::size_t cols = 0;

    std::array<double, 6> geotransform{};

    std::string projection_wkt;

    std::optional<double> nodata;
};

struct ByteRaster {
    RasterMetadata metadata;

    std::vector<std::uint8_t> values;

    std::uint8_t at(
        std::ptrdiff_t row,
        std::ptrdiff_t col
    ) const;
};

ByteRaster readByteRaster(
    const std::string& path
);

struct Int16Raster {
    RasterMetadata metadata;

    std::vector<std::int16_t> values;

    std::int16_t at(
        std::ptrdiff_t row,
        std::ptrdiff_t col
    ) const;
};

Int16Raster readInt16Raster(
    const std::string& path
);

void validateRasterAlignment(
    const RasterMetadata& reference,
    const RasterMetadata& candidate
);

} // namespace wildfire
