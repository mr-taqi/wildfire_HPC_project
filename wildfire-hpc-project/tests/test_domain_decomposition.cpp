#include "DomainDecomposition.hpp"

#include <algorithm>
#include <cstddef>
#include <iostream>
#include <limits>
#include <stdexcept>

using namespace wildfire;

namespace {

void check(
    bool condition,
    const char* message
) {

    if (!condition) {

        throw std::runtime_error(message);
    }
}

template<typename Function>
void expectRejected(Function action) {

    bool rejected = false;

    try {

        action();

    } catch (const std::invalid_argument&) {

        rejected = true;

    } catch (const std::out_of_range&) {

        rejected = true;

    } catch (const std::overflow_error&) {

        rejected = true;
    }

    check(
        rejected,
        "Invalid decomposition was accepted"
    );
}

void testPartition(
    std::size_t rows,
    std::size_t columns,
    int processes
) {

    std::size_t next_row = 0;

    std::size_t total_cells = 0;

    std::size_t minimum_rows = rows;

    std::size_t maximum_rows = 0;

    for (int rank = 0;
         rank < processes;
         ++rank) {

        const auto partition =
            decomposeRows(
                rows,
                columns,
                processes,
                rank
            );

        check(
            partition.first_row == next_row,
            "Gap or overlap in domain ownership"
        );

        check(
            partition.local_rows > 0,
            "Empty physical domain"
        );

        check(
            partition.global_rows == rows &&
            partition.columns == columns &&
            partition.rank == rank &&
            partition.processes == processes,
            "Partition metadata mismatch"
        );

        check(
            partition.endRow() <= rows,
            "Partition exceeds global grid"
        );

        check(
            partition.hasUpperNeighbour()
                == (rank > 0),
            "Incorrect upper neighbour"
        );

        check(
            partition.hasLowerNeighbour()
                == (rank < processes - 1),
            "Incorrect lower neighbour"
        );

        for (
            std::size_t local = 0;
            local < partition.local_rows;
            ++local
        ) {

            const auto global =
                partition.globalRow(local);

            check(
                global == next_row + local,
                "Incorrect global row conversion"
            );

            check(
                partition.ownsRow(global),
                "Owned row rejected"
            );

            check(
                partition.localRow(global)
                    == local,
                "Incorrect local row conversion"
            );
        }

        check(
            !partition.ownsRow(
                partition.endRow()
            ),
            "Exclusive end row incorrectly owned"
        );

        expectRejected([&] {

            partition.globalRow(
                partition.local_rows
            );
        });

        expectRejected([&] {

            partition.localRow(
                partition.endRow()
            );
        });

        if (partition.first_row > 0) {

            check(
                !partition.ownsRow(
                    partition.first_row - 1
                ),
                "Previous rank row incorrectly owned"
            );
        }

        next_row = partition.endRow();

        total_cells += partition.localCells();

        minimum_rows = std::min(
            minimum_rows,
            partition.local_rows
        );

        maximum_rows = std::max(
            maximum_rows,
            partition.local_rows
        );
    }

    check(
        next_row == rows,
        "Incomplete global row coverage"
    );

    check(
        total_cells == rows * columns,
        "Incorrect global cell accounting"
    );

    check(
        maximum_rows - minimum_rows <= 1,
        "Unbalanced row decomposition"
    );
}

} // namespace

int main() {

    try {

        std::size_t cases = 0;

        for (
            std::size_t rows = 1;
            rows <= 128;
            ++rows
        ) {

            for (
                int processes = 1;
                processes <= static_cast<int>(rows);
                ++processes
            ) {

                testPartition(
                    rows,
                    37,
                    processes
                );

                ++cases;
            }
        }

        expectRejected([] {

            decomposeRows(0, 10, 1, 0);
        });

        expectRejected([] {

            decomposeRows(10, 0, 1, 0);
        });

        expectRejected([] {

            decomposeRows(10, 10, 0, 0);
        });

        expectRejected([] {

            decomposeRows(10, 10, 2, -1);
        });

        expectRejected([] {

            decomposeRows(10, 10, 2, 2);
        });

        expectRejected([] {

            decomposeRows(3, 10, 4, 0);
        });

        expectRejected([] {

            decomposeRows(
                std::numeric_limits<
                    std::size_t
                >::max(),
                2,
                1,
                0
            );
        });

        std::cout
            << "[PASS] Domain decomposition cases: "
            << cases << '\n';

        std::cout
            << "[PASS] Complete row ownership\n"
            << "[PASS] No gaps or overlaps\n"
            << "[PASS] Balanced decomposition\n"
            << "[PASS] Global/local index mapping\n"
            << "[PASS] Invalid input rejection\n"
            << "ALL DOMAIN DECOMPOSITION TESTS PASSED\n";

        return 0;

    } catch (const std::exception& error) {

        std::cerr
            << "ERROR: "
            << error.what()
            << '\n';

        return 1;
    }
}
