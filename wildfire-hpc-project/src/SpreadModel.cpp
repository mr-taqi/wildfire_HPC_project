#include "SpreadModel.hpp"

#include <array>
#include <utility>

namespace wildfire {

bool SpreadModel::hasBurningNeighbour(
    const Grid& grid,
    std::ptrdiff_t row,
    std::ptrdiff_t col
) const {
    constexpr std::array<
        std::pair<std::ptrdiff_t, std::ptrdiff_t>,
        4
    > offsets{{
        {-1, 0},
        { 1, 0},
        { 0,-1},
        { 0, 1}
    }};

    for (const auto& offset : offsets) {
        const auto neighbour_row =
            row + offset.first;

        const auto neighbour_col =
            col + offset.second;

        if (grid.inBounds(
                neighbour_row,
                neighbour_col
            ) &&
            grid.at(
                neighbour_row,
                neighbour_col
            ) == CellState::Burning) {
            return true;
        }
    }

    return false;
}

CellState SpreadModel::nextState(
    const Grid& grid,
    std::ptrdiff_t row,
    std::ptrdiff_t col
) const {
    const CellState state = grid.at(row, col);

    if (state == CellState::Unburned &&
        hasBurningNeighbour(grid, row, col)) {
        return CellState::Burning;
    }

    return state;
}

void SpreadModel::step(FireState& fire) const {
    {
        const Grid& current = fire.current();

        const auto rows =
            static_cast<std::ptrdiff_t>(
                current.rows()
            );

        const auto cols =
            static_cast<std::ptrdiff_t>(
                current.cols()
            );

        for (std::ptrdiff_t row = 0;
             row < rows; ++row) {

            for (std::ptrdiff_t col = 0;
                 col < cols; ++col) {

                fire.setNext(
                    row,
                    col,
                    nextState(current, row, col)
                );
            }
        }
    }

    fire.advance();
}

} // namespace wildfire
