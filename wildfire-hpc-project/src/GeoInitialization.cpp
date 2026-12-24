#include "GeoInitialization.hpp"

#include <limits>
#include <stdexcept>
#include <string>

namespace wildfire {

CellState classifyGeographicalCell(
    std::uint8_t fuel_code,
    std::uint8_t domain_value
) {
    if (domain_value == 0) {
        return CellState::Excluded;
    }

    if (domain_value != 1) {
        throw std::runtime_error(
            "Invalid domain mask value: " +
            std::to_string(domain_value)
        );
    }

    switch (fuel_code) {
        case 1:
        case 2:
        case 3:
        case 4:
        case 5:
        case 8:
        case 9:
        case 10:
            return CellState::Unburned;

        case 6:
        case 7:
            return CellState::NonBurnable;

        default:
            throw std::runtime_error(
                "Invalid fuel code in valid domain: " +
                std::to_string(fuel_code)
            );
    }
}

FireState initializeGeographicalFireState(
    const ByteRaster& fuel,
    const ByteRaster& domain
) {
    validateRasterAlignment(
        fuel.metadata,
        domain.metadata
    );

    if (!fuel.metadata.nodata.has_value() ||
        fuel.metadata.nodata.value() != 0.0) {

        throw std::runtime_error(
            "Expected fuel NoData value of zero"
        );
    }

    if (domain.metadata.nodata.has_value()) {
        throw std::runtime_error(
            "Domain mask must not assign NoData"
        );
    }

    const auto rows = fuel.metadata.rows;
    const auto cols = fuel.metadata.cols;

    if (rows >
        std::numeric_limits<std::size_t>::max() / cols) {

        throw std::overflow_error(
            "Geographical grid size overflow"
        );
    }

    const auto cell_count = rows * cols;

    if (fuel.values.size() != cell_count ||
        domain.values.size() != cell_count) {

        throw std::runtime_error(
            "Raster storage size does not match dimensions"
        );
    }

    FireState fire(
        rows,
        cols,
        CellState::Excluded
    );

    std::size_t index = 0;

    for (std::size_t row = 0; row < rows; ++row) {

        for (std::size_t col = 0; col < cols;
             ++col, ++index) {

            const auto state =
                classifyGeographicalCell(
                    fuel.values[index],
                    domain.values[index]
                );

            fire.initializeCell(
                static_cast<std::ptrdiff_t>(row),
                static_cast<std::ptrdiff_t>(col),
                state
            );
        }
    }

    return fire;
}

} // namespace wildfire
