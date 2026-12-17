#pragma once

#include <cstddef>
#include <vector>

#include "CellState.hpp"

namespace wildfire {

class Grid {
public:
    Grid(
        std::size_t rows,
        std::size_t cols,
        CellState initial = CellState::Unburned
    );

    std::size_t rows() const noexcept;
    std::size_t cols() const noexcept;
    std::size_t size() const noexcept;

    bool inBounds(
        std::ptrdiff_t row,
        std::ptrdiff_t col
    ) const noexcept;

    std::size_t index(
        std::ptrdiff_t row,
        std::ptrdiff_t col
    ) const;

    CellState& at(
        std::ptrdiff_t row,
        std::ptrdiff_t col
    );

    const CellState& at(
        std::ptrdiff_t row,
        std::ptrdiff_t col
    ) const;

private:
    std::size_t rows_;
    std::size_t cols_;

    std::vector<CellState> cells_;
};

} // namespace wildfire
