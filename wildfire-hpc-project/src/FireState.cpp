#include "FireState.hpp"

#include <limits>
#include <stdexcept>

namespace wildfire {

FireState::FireState(
    std::size_t rows,
    std::size_t cols,
    CellState initial
)
    : buffers_{
        Grid(rows, cols, initial),
        Grid(rows, cols, initial)
    }
{
}

const Grid& FireState::current() const noexcept {
    return buffers_[current_index_];
}

const Grid& FireState::next() const noexcept {
    return buffers_[1 - current_index_];
}

std::size_t FireState::timestep() const noexcept {
    return timestep_;
}

void FireState::initializeCell(
    std::ptrdiff_t row,
    std::ptrdiff_t col,
    CellState state
) {
    if (timestep_ != 0) {
        throw std::logic_error(
            "Initialization is only allowed at timestep zero"
        );
    }

    buffers_[0].at(row, col) = state;
    buffers_[1].at(row, col) = state;
}

void FireState::setNext(
    std::ptrdiff_t row,
    std::ptrdiff_t col,
    CellState state
) {
    buffers_[1 - current_index_].at(row, col) = state;
}

void FireState::advance() {
    if (timestep_ ==
        std::numeric_limits<std::size_t>::max()) {
        throw std::overflow_error(
            "Timestep counter overflow"
        );
    }

    current_index_ = 1 - current_index_;
    ++timestep_;
}

} // namespace wildfire
