#pragma once

#include <array>
#include <cstddef>
#include <cstdint>
#include <vector>

#include "Grid.hpp"

namespace wildfire {

using ArrivalTime = std::int32_t;

static_assert(
    sizeof(ArrivalTime) == 4,
    "ArrivalTime must occupy four bytes"
);

class FireState {
public:
    static constexpr ArrivalTime Excluded = -1;
    static constexpr ArrivalTime NonBurnable = -2;
    static constexpr ArrivalTime Unreached = -3;
    static constexpr ArrivalTime UnknownArrival = -4;

    FireState(
        std::size_t rows,
        std::size_t cols,
        CellState initial = CellState::Unburned
    );

    const Grid& current() const noexcept;

    const Grid& next() const noexcept;

    std::size_t timestep() const noexcept;

    ArrivalTime arrivalAt(
        std::ptrdiff_t row,
        std::ptrdiff_t col
    ) const;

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

    void advance(bool parallel = false);

private:
    static ArrivalTime initialArrival(
        CellState state
    );

    std::array<Grid, 2> buffers_;

    std::vector<ArrivalTime> arrival_times_;

    std::size_t current_index_ = 0;
    std::size_t timestep_ = 0;
};

} // namespace wildfire
