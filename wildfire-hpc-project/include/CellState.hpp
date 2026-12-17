#pragma once

#include <cstdint>

namespace wildfire {

enum class CellState : std::uint8_t {
    Unburned = 0,
    Burning = 1,
    Burned = 2,
    NonBurnable = 3,
    Excluded = 4
};

static_assert(
    sizeof(CellState) == 1,
    "CellState must occupy one byte"
);

} // namespace wildfire
