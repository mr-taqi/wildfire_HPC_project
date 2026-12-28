#include "FireState.hpp"

#include <limits>
#include <stdexcept>

namespace wildfire {

ArrivalTime FireState::initialArrival(
    CellState state
) {
    switch (state) {
        case CellState::Unburned:
            return Unreached;

        case CellState::Burning:
            return 0;

        case CellState::Burned:
            return UnknownArrival;

        case CellState::NonBurnable:
            return NonBurnable;

        case CellState::Excluded:
            return Excluded;
    }

    throw std::invalid_argument(
        "Invalid initial cell state"
    );
}

FireState::FireState(
    std::size_t rows,
    std::size_t cols,
    CellState initial
)
    : buffers_{
        Grid(rows, cols, initial),
        Grid(rows, cols, initial)
    },
      arrival_times_(
          buffers_[0].size(),
          initialArrival(initial)
      )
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

ArrivalTime FireState::arrivalAt(
    std::ptrdiff_t row,
    std::ptrdiff_t col
) const {
    return arrival_times_[current().index(row, col)];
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

    const auto index = current().index(row, col);
    const auto arrival = initialArrival(state);

    buffers_[0].at(row, col) = state;
    buffers_[1].at(row, col) = state;

    arrival_times_[index] = arrival;
}

void FireState::setNext(
    std::ptrdiff_t row,
    std::ptrdiff_t col,
    CellState state
) {
    buffers_[1 - current_index_].at(row, col) = state;
}

void FireState::advance(bool parallel) {

#ifndef WILDFIRE_HAS_OPENMP
    if (parallel) {
        throw std::invalid_argument(
            "OpenMP support is not enabled"
        );
    }
#endif

    if (timestep_ ==
        std::numeric_limits<std::size_t>::max()) {
        throw std::overflow_error(
            "Timestep counter overflow"
        );
    }

    if (timestep_ >= static_cast<std::size_t>(
            std::numeric_limits<ArrivalTime>::max())) {
        throw std::overflow_error(
            "Arrival timestep range exceeded"
        );
    }

    const auto next_timestep =
        static_cast<ArrivalTime>(timestep_ + 1);

    const Grid& current_grid = current();
    const Grid& next_grid = next();

    const auto rows =
        static_cast<std::ptrdiff_t>(
            current_grid.rows()
        );

    const auto cols =
        static_cast<std::ptrdiff_t>(
            current_grid.cols()
        );

#ifdef WILDFIRE_HAS_OPENMP
    #pragma omp parallel for schedule(static) if(parallel)
#endif
    for (std::ptrdiff_t row = 0;
         row < rows; ++row) {

        for (std::ptrdiff_t col = 0;
             col < cols; ++col) {

            const auto index =
                static_cast<std::size_t>(row)
                * static_cast<std::size_t>(cols)
                + static_cast<std::size_t>(col);


            if (arrival_times_[index] == Unreached &&
                current_grid.at(row, col) ==
                    CellState::Unburned &&
                next_grid.at(row, col) ==
                    CellState::Burning) {

                arrival_times_[index] = next_timestep;
            }
        }
    }

    current_index_ = 1 - current_index_;
    ++timestep_;
}

} // namespace wildfire
