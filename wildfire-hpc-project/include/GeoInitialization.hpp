#pragma once

#include "FireState.hpp"
#include "GeoRaster.hpp"

namespace wildfire {

CellState classifyGeographicalCell(
    std::uint8_t fuel_code,
    std::uint8_t domain_value
);

FireState initializeGeographicalFireState(
    const ByteRaster& fuel,
    const ByteRaster& domain
);

} // namespace wildfire
