#pragma once

#include <cstddef>

namespace wildfire {

struct RowPartition {

    std::size_t global_rows;
    std::size_t columns;

    int rank;
    int processes;

    std::size_t first_row;
    std::size_t local_rows;

    std::size_t endRow() const noexcept;

    std::size_t localCells() const noexcept;

    bool ownsRow(
        std::size_t global_row
    ) const noexcept;

    std::size_t globalRow(
        std::size_t local_row
    ) const;

    std::size_t localRow(
        std::size_t global_row
    ) const;

    bool hasUpperNeighbour() const noexcept;

    bool hasLowerNeighbour() const noexcept;
};

RowPartition decomposeRows(
    std::size_t rows,
    std::size_t columns,
    int processes,
    int rank
);

} // namespace wildfire
