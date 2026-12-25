#pragma once

#include <string>

#include "FireState.hpp"
#include "GeoRaster.hpp"

namespace wildfire {

void writeSimulationOutputs(
    const FireState& fire,
    const RasterMetadata& reference,
    const std::string& output_directory
);

} // namespace wildfire
