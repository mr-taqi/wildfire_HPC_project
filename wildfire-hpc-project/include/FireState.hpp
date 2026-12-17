#pragma once

#include <array>
#include <cstddef>

#include "Grid.hpp"

namespace wildfire {

class FireState {
public:
    FireState(
        std::size_t rows,
        std::size_t cols,
        CellState initial = CellState::Unburned
    );

    const Grid& current() const noexcept;

    const Grid& next() const noexcept;

    std::size_t timestep() const noexcept;

    void initializeCell(
        std::ptrdiff_t row,
        std::ptrdiff_t col,
        CellState state
    );

    void setNext(
        std::ptrdiff_t row,
        std::ptrdiff_t col,
        CellState state
    );

    void advance();

private:
    std::array<Grid, 2> buffers_;

    std::size_t current_index_ = 0;
    std::size_t timestep_ = 0;
};

} // namespace wildfire
