#include "DomainDecomposition.hpp"

#include <algorithm>
#include <limits>
#include <stdexcept>

namespace wildfire {

std::size_t RowPartition::endRow()
    const noexcept {

    return first_row + local_rows;
}

std::size_t RowPartition::localCells()
    const noexcept {

    return local_rows * columns;
}

bool RowPartition::ownsRow(
    std::size_t global_row
) const noexcept {

    return global_row >= first_row
        && global_row < endRow();
}

std::size_t RowPartition::globalRow(
    std::size_t local_row
) const {

    if (local_row >= local_rows) {

        throw std::out_of_range(
            "Local row outside owned domain"
        );
    }

    return first_row + local_row;
}

std::size_t RowPartition::localRow(
    std::size_t global_row
) const {

    if (!ownsRow(global_row)) {

        throw std::out_of_range(
            "Global row outside owned domain"
        );
    }

    return global_row - first_row;
}

bool RowPartition::hasUpperNeighbour()
    const noexcept {

    return rank > 0;
}

bool RowPartition::hasLowerNeighbour()
    const noexcept {

    return rank < processes - 1;
}

RowPartition decomposeRows(
    std::size_t rows,
    std::size_t columns,
    int processes,
    int rank
) {

    if (rows == 0 || columns == 0) {

        throw std::invalid_argument(
            "Invalid global grid dimensions"
        );
    }

    if (processes <= 0 ||
        rank < 0 ||
        rank >= processes) {

        throw std::invalid_argument(
            "Invalid MPI rank or process count"
        );
    }

    const auto p =
        static_cast<std::size_t>(processes);

    const auto id =
        static_cast<std::size_t>(rank);

    // Initially require every rank to own
    // at least one physical row.

    if (p > rows) {

        throw std::invalid_argument(
            "MPI processes exceed global rows"
        );
    }

    if (rows >
        std::numeric_limits<std::size_t>::max()
            / columns) {

        throw std::overflow_error(
            "Global grid size overflow"
        );
    }

    const auto base = rows / p;

    const auto remainder = rows % p;

    const auto local_rows =
        base + (id < remainder ? 1 : 0);

    const auto first_row =
        id * base + std::min(id, remainder);

    return {

        rows,
        columns,

        rank,
        processes,

        first_row,
        local_rows
    };
}

} // namespace wildfire
