#include "GeoInitialization.hpp"

#include <ogr_spatialref.h>

#include <cmath>
#include <utility>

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


GeographicalEnvironment initializeGeographicalEnvironment(
    const ByteRaster& fuel,
    const ByteRaster& domain,
    const Int16Raster& elevation
) {

    validateRasterAlignment(
        fuel.metadata,
        domain.metadata
    );

    validateRasterAlignment(
        fuel.metadata,
        elevation.metadata
    );

    const auto& gt = fuel.metadata.geotransform;

    // The current propagation engine assumes a
    // north-up, axis-aligned geographical grid.

    if (gt[2] != 0.0 || gt[4] != 0.0 ||
        gt[1] <= 0.0 || gt[5] >= 0.0) {

        throw std::runtime_error(
            "Expected north-up geographical grid"
        );
    }

    const double pixel_width = gt[1];

    const double pixel_height = -gt[5];

    OGRSpatialReference crs;

    if (crs.SetFromUserInput(
            fuel.metadata.projection_wkt.c_str()
        ) != OGRERR_NONE) {

        throw std::runtime_error(
            "Invalid environmental grid CRS"
        );
    }

    if (!crs.IsProjected()) {

        throw std::runtime_error(
            "Environmental grid must use projected CRS"
        );
    }

    const double linear_units = crs.GetLinearUnits();

    if (!std::isfinite(linear_units) ||
        std::abs(linear_units - 1.0) > 1e-12) {

        throw std::runtime_error(
            "Environmental grid must use metre units"
        );
    }

    const auto rows = fuel.metadata.rows;
    const auto cols = fuel.metadata.cols;

    if (rows >
        std::numeric_limits<std::size_t>::max() / cols) {

        throw std::overflow_error(
            "Environmental grid size overflow"
        );
    }

    const auto count = rows * cols;

    if (count >
        std::numeric_limits<std::uint32_t>::max()) {

        throw std::overflow_error(
            "Environmental cell index overflow"
        );
    }

    if (elevation.values.size() != count) {

        throw std::runtime_error(
            "Elevation storage size mismatch"
        );
    }

    // The DEM reader preserves NoData metadata.
    // Reject metadata that cannot describe an Int16 value.

    if (elevation.metadata.nodata.has_value()) {

        const double nodata =
            elevation.metadata.nodata.value();

        if (!std::isfinite(nodata) ||
            std::trunc(nodata) != nodata ||
            nodata <
                std::numeric_limits<std::int16_t>::min() ||
            nodata >
                std::numeric_limits<std::int16_t>::max()) {

            throw std::runtime_error(
                "Invalid Int16 elevation NoData metadata"
            );
        }
    }

    // Reuse the existing validated geographical
    // classification and initialization implementation.

    auto fire = initializeGeographicalFireState(
        fuel,
        domain
    );

    std::vector<EnvironmentalCell> environment;

    environment.resize(count);

    for (std::size_t i = 0; i < count; ++i) {

        const auto state = classifyGeographicalCell(
            fuel.values[i],
            domain.values[i]
        );

        if (state == CellState::Excluded) {

            environment[i] = EnvironmentalCell{
                0.0,
                0
            };

            continue;
        }

        const double height =
            static_cast<double>(elevation.values[i]);

        const bool missing =
            elevation.metadata.nodata.has_value()
            && height == elevation.metadata.nodata.value();

        if (state == CellState::Unburned && missing) {

            throw std::runtime_error(
                "Missing burnable elevation at index "
                + std::to_string(i)
            );
        }

        environment[i] = EnvironmentalCell{
            missing ? 0.0 : height,
            fuel.values[i]
        };
    }

    return GeographicalEnvironment{
        std::move(fire),
        std::move(environment),
        pixel_width,
        pixel_height
    };
}

} // namespace wildfire
