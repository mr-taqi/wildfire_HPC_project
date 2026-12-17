#include "Grid.hpp"

#include <limits>
#include <stdexcept>

namespace wildfire {

Grid::Grid(
    std::size_t rows,
    std::size_t cols,
    CellState initial
)
    : rows_(rows),
      cols_(cols)
{
    if (rows == 0 || cols == 0) {
        throw std::invalid_argument(
            "Grid dimensions must be positive"
        );
    }

    const auto max_coordinate =
        static_cast<std::size_t>(
            std::numeric_limits<std::ptrdiff_t>::max()
        );

    if (rows > max_coordinate ||
        cols > max_coordinate) {
        throw std::length_error(
            "Grid dimensions exceed coordinate range"
        );
    }

    if (rows > cells_.max_size() / cols) {
        throw std::length_error(
            "Grid dimensions exceed storage capacity"
        );
    }

    cells_.assign(rows * cols, initial);
}

std::size_t Grid::rows() const noexcept {
    return rows_;
}

std::size_t Grid::cols() const noexcept {
    return cols_;
}

std::size_t Grid::size() const noexcept {
    return cells_.size();
}

bool Grid::inBounds(
    std::ptrdiff_t row,
    std::ptrdiff_t col
) const noexcept {
    return row >= 0 &&
           col >= 0 &&
           static_cast<std::size_t>(row) < rows_ &&
           static_cast<std::size_t>(col) < cols_;
}

std::size_t Grid::index(
    std::ptrdiff_t row,
    std::ptrdiff_t col
) const {
    if (!inBounds(row, col)) {
        throw std::out_of_range(
            "Grid coordinates out of bounds"
        );
    }

    return static_cast<std::size_t>(row) * cols_
         + static_cast<std::size_t>(col);
}

CellState& Grid::at(
    std::ptrdiff_t row,
    std::ptrdiff_t col
) {
    return cells_[index(row, col)];
}

const CellState& Grid::at(
    std::ptrdiff_t row,
    std::ptrdiff_t col
) const {
    return cells_[index(row, col)];
}

} // namespace wildfire
