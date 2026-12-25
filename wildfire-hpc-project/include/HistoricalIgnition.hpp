#pragma once

#include <cstddef>
#include <string>
#include <vector>

#include "FireState.hpp"

namespace wildfire {

struct IgnitionCell {
    std::ptrdiff_t row;
    std::ptrdiff_t col;
};

std::vector<IgnitionCell> loadHistoricalIgnitions(
    const std::string& path
);

void initializeHistoricalIgnitions(
    FireState& fire,
    const std::vector<IgnitionCell>& cells
);

} // namespace wildfire
