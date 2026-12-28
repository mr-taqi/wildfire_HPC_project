#include "HaloExchange.hpp"
#include "CellState.hpp"

#include <mpi.h>

#include <cstddef>
#include <cstdint>
#include <iostream>
#include <stdexcept>
#include <vector>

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

std::uint8_t stateValue(
    std::size_t row,
    std::size_t col,
    std::size_t step
) {

    return static_cast<std::uint8_t>(
        (row * 3 + col + step) % 5
    );
}

std::uint8_t fuelValue(
    std::size_t row,
    std::size_t col
) {

    return static_cast<std::uint8_t>(
        (row * 7 + col) % 11
    );
}

double elevationValue(
    std::size_t row,
    std::size_t col
) {

    return 1000.0
        + 17.0 * row
        + 0.25 * col;
}

void runCase(
    std::size_t rows,
    std::size_t cols,
    int rank,
    int size
) {

    const auto partition =
        decomposeRows(
            rows, cols, size, rank
        );

    HaloExchange exchange(
        partition,
        MPI_COMM_WORLD
    );

    std::vector<std::uint8_t> states(
        partition.localCells()
    );

    std::vector<std::uint8_t> fuels(
        partition.localCells()
    );

    std::vector<double> elevations(
        partition.localCells()
    );

    for (
        std::size_t r = 0;
        r < partition.local_rows;
        ++r
    ) {

        const auto global =
            partition.globalRow(r);

        for (
            std::size_t c = 0;
            c < cols;
            ++c
        ) {

            const auto index = r * cols + c;

            fuels[index] =
                fuelValue(global, c);

            elevations[index] =
                elevationValue(global, c);
        }
    }

    const auto fuel_halos =
        exchange.exchange(
            fuels,
            std::uint8_t{0}
        );

    const auto elevation_halos =
        exchange.exchange(
            elevations,
            -9999.0
        );

    for (
        std::size_t c = 0;
        c < cols;
        ++c
    ) {

        if (partition.hasUpperNeighbour()) {

            check(
                fuel_halos.upper[c] ==
                    fuelValue(
                        partition.first_row - 1,
                        c
                    ),
                "Incorrect upper fuel halo"
            );

            check(
                elevation_halos.upper[c] ==
                    elevationValue(
                        partition.first_row - 1,
                        c
                    ),
                "Incorrect upper elevation halo"
            );

        } else {

            check(
                fuel_halos.upper[c] == 0,
                "Incorrect upper fuel boundary"
            );

            check(
                elevation_halos.upper[c]
                    == -9999.0,
                "Incorrect upper elevation boundary"
            );
        }

        if (partition.hasLowerNeighbour()) {

            check(
                fuel_halos.lower[c] ==
                    fuelValue(
                        partition.endRow(), c
                    ),
                "Incorrect lower fuel halo"
            );

            check(
                elevation_halos.lower[c] ==
                    elevationValue(
                        partition.endRow(), c
                    ),
                "Incorrect lower elevation halo"
            );

        } else {

            check(
                fuel_halos.lower[c] == 0,
                "Incorrect lower fuel boundary"
            );

            check(
                elevation_halos.lower[c]
                    == -9999.0,
                "Incorrect lower elevation boundary"
            );
        }
    }

    const auto excluded =
        static_cast<std::uint8_t>(
            CellState::Excluded
        );

    // Repeat communication with changing data
    // to detect stale or incorrectly matched halos.

    for (
        std::size_t step = 0;
        step < 20;
        ++step
    ) {

        for (
            std::size_t r = 0;
            r < partition.local_rows;
            ++r
        ) {

            for (
                std::size_t c = 0;
                c < cols;
                ++c
            ) {

                states[r * cols + c] =
                    stateValue(
                        partition.globalRow(r),
                        c,
                        step
                    );
            }
        }

        const auto original = states;

        const auto halos =
            exchange.exchange(
                states,
                excluded
            );

        check(
            states == original,
            "Halo exchange modified owned cells"
        );

        check(
            halos.upper.size() == cols &&
            halos.lower.size() == cols,
            "Incorrect halo dimensions"
        );

        for (
            std::size_t c = 0;
            c < cols;
            ++c
        ) {

            const auto expected_upper =
                partition.hasUpperNeighbour()
                ? stateValue(
                    partition.first_row - 1,
                    c,
                    step
                )
                : excluded;

            const auto expected_lower =
                partition.hasLowerNeighbour()
                ? stateValue(
                    partition.endRow(),
                    c,
                    step
                )
                : excluded;

            check(
                halos.upper[c] == expected_upper,
                "Incorrect upper fire-state halo"
            );

            check(
                halos.lower[c] == expected_lower,
                "Incorrect lower fire-state halo"
            );

            // Diagonal source data must also
            // be available across rank boundaries.

            if (
                c + 1 < cols &&
                partition.hasUpperNeighbour()
            ) {

                check(
                    halos.upper[c + 1] ==
                        stateValue(
                            partition.first_row - 1,
                            c + 1,
                            step
                        ),
                    "Incorrect upper diagonal data"
                );
            }

            if (
                c > 0 &&
                partition.hasLowerNeighbour()
            ) {

                check(
                    halos.lower[c - 1] ==
                        stateValue(
                            partition.endRow(),
                            c - 1,
                            step
                        ),
                    "Incorrect lower diagonal data"
                );
            }
        }
    }

    if (rank == 0) {

        std::cout

            << "[PASS] Grid: "
            << rows << " x " << cols

            << " | MPI ranks: "
            << size

            << " | Repeated exchanges: 20"

            << std::endl;
    }
}

} // namespace

int main(int argc, char** argv) {

    MPI_Init(&argc, &argv);

    int rank = 0;
    int size = 0;

    MPI_Comm_rank(MPI_COMM_WORLD, &rank);
    MPI_Comm_size(MPI_COMM_WORLD, &size);

    try {

        // Balanced decomposition.

        runCase(
            static_cast<std::size_t>(size) * 3,
            13,
            rank,
            size
        );

        // Uneven decomposition.

        runCase(
            static_cast<std::size_t>(size) * 2 + 1,
            17,
            rank,
            size
        );

        // Exactly one physical row per rank.

        runCase(
            static_cast<std::size_t>(size),
            9,
            rank,
            size
        );

        // Single-column grid.

        runCase(
            static_cast<std::size_t>(size) + 1,
            1,
            rank,
            size
        );

        // Verify local input rejection.

        {

            const auto partition = decomposeRows(
                static_cast<std::size_t>(size),
                5,
                size,
                rank
            );

            HaloExchange exchange(
                partition,
                MPI_COMM_WORLD
            );

            bool rejected = false;

            try {

                exchange.exchange(
                    std::vector<std::uint8_t>{},
                    std::uint8_t{0}
                );

            } catch (
                const std::invalid_argument&
            ) {

                rejected = true;
            }

            check(
                rejected,
                "Invalid owned size accepted"
            );
        }

        MPI_Barrier(MPI_COMM_WORLD);

        if (rank == 0) {

            std::cout

                << "[PASS] Fire-state halo exchange\n"

                << "[PASS] Static fuel halo exchange\n"

                << "[PASS] Static elevation halo exchange\n"

                << "[PASS] Physical boundaries\n"

                << "[PASS] Cross-rank diagonal data\n"

                << "[PASS] Owned cells preserved\n"

                << "[PASS] Invalid input rejection\n"

                << "ALL MPI HALO EXCHANGE TESTS PASSED"

                << std::endl;
        }

        MPI_Finalize();

        return 0;

    } catch (const std::exception& error) {

        std::cerr

            << "Rank " << rank

            << " ERROR: " << error.what()

            << std::endl;

        MPI_Abort(MPI_COMM_WORLD, 1);

        return 1;
    }
}
