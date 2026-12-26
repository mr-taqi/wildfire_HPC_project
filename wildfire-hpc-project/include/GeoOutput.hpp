#pragma once

#include <string>
#include <optional>

#include "FireState.hpp"
#include "GeoRaster.hpp"

namespace wildfire {

void writeSimulationOutputs(
    const FireState& fire,
    const RasterMetadata& reference,
    const std::string& output_directory,
    std::optional<double> physical_timestep_seconds = std::nullopt
);

} // namespace wildfire
