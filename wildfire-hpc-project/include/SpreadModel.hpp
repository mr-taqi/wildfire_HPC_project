#pragma once

#include "FireState.hpp"

namespace wildfire {

class SpreadModel {
public:
    void step(FireState& fire) const;

private:
    bool hasBurningNeighbour(
        const Grid& grid,
        std::ptrdiff_t row,
        std::ptrdiff_t col
    ) const;

    CellState nextState(
        const Grid& grid,
        std::ptrdiff_t row,
        std::ptrdiff_t col
    ) const;
};

} // namespace wildfire
