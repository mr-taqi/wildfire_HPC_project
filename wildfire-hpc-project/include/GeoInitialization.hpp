#pragma once

#include "FireState.hpp"
#include "GeoRaster.hpp"
#include "EnvironmentalRunner.hpp"

#include <vector>

namespace wildfire {

CellState classifyGeographicalCell(
    std::uint8_t fuel_code,
    std::uint8_t domain_value
);

FireState initializeGeographicalFireState(
    const ByteRaster& fuel,
    const ByteRaster& domain
);


struct GeographicalEnvironment {

    FireState fire;

    std::vector<EnvironmentalCell> environment;

    double pixel_width;

    double pixel_height;
};

GeographicalEnvironment initializeGeographicalEnvironment(
    const ByteRaster& fuel,
    const ByteRaster& domain,
    const Int16Raster& elevation
);

} // namespace wildfire
