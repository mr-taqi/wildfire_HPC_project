#include "MPIEnvironmentalRunner.hpp"

#include <mpi.h>

#include <cstddef>
#include <cstdint>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <vector>

using namespace wildfire;

namespace {

void check(bool condition, const char* message) {

    if (!condition) {
        throw std::runtime_error(message);
    }
}

void compare(
    const FireState& reference,
    const EnvironmentalRunner& serial_runner,
    const FireState& local,
    const MPIEnvironmentalRunner& mpi_runner
) {

    const auto& part = mpi_runner.partition();

    check(
        reference.timestep() == local.timestep(),
        "Timestep mismatch"
    );

    check(
        serial_runner.elapsedSeconds() ==
            mpi_runner.elapsedSeconds(),
        "Elapsed time mismatch"
    );

    for (std::size_t r = 0; r < part.local_rows; ++r) {

        const auto global_r = part.globalRow(r);

        for (std::size_t c = 0; c < part.columns; ++c) {

            check(
                reference.current().at(global_r, c) ==
                    local.current().at(r, c),
                "Current fire state mismatch"
            );

            check(
                reference.next().at(global_r, c) ==
                    local.next().at(r, c),
                "Next buffer mismatch"
            );

            check(
                reference.arrivalAt(global_r, c) ==
                    local.arrivalAt(r, c),
                "Arrival timestep mismatch"
            );

            const auto global_index =
                global_r * part.columns + c;

            const auto local_index =
                r * part.columns + c;

            for (std::size_t d = 0; d < 8; ++d) {

                check(
                    serial_runner.progressAt(global_index, d) ==
                        mpi_runner.progressAt(local_index, d),
                    "Directional progress mismatch"
                );
            }
        }
    }
}

FireState localize(
    const FireState& global,
    const RowPartition& part
) {

    FireState local(
        part.local_rows,
        part.columns
    );

    for (std::size_t r = 0; r < part.local_rows; ++r) {

        for (std::size_t c = 0; c < part.columns; ++c) {

            local.initializeCell(
                r,
                c,
                global.current().at(part.globalRow(r), c)
            );
        }
    }

    return local;
}

std::vector<EnvironmentalCell> localEnvironment(
    const std::vector<EnvironmentalCell>& global,
    const RowPartition& part
) {

    const auto first =
        global.begin() + part.first_row * part.columns;

    return {
        first,
        first + part.localCells()
    };
}

void runGeneralCase(
    std::size_t rows,
    std::size_t cols,
    int rank,
    int size
) {

    const auto part = decomposeRows(
        rows, cols, size, rank
    );

    FireState reference(rows, cols);

    std::vector<EnvironmentalCell> environment(
        rows * cols
    );

    for (std::size_t r = 0; r < rows; ++r) {

        for (std::size_t c = 0; c < cols; ++c) {

            const auto index = r * cols + c;

            environment[index] = {

                1000.0 + 2.0 * r + 3.0 * c,

                static_cast<std::uint8_t>(
                    1 + index % 5
                )
            };

            if (
                cols > 4 &&
                c == cols / 2 &&
                r != rows / 2
            ) {

                environment[index].fuel = 6;

                reference.initializeCell(
                    r, c, CellState::NonBurnable
                );
            }

            if (cols > 4 && c == 0) {

                environment[index].fuel = 0;

                reference.initializeCell(
                    r, c, CellState::Excluded
                );
            }
        }
    }

    // Choose a seed for every rank so that all partitions
    // participate, including one-row partitions.

    for (int p = 0; p < size; ++p) {

        const auto owner = decomposeRows(
            rows, cols, size, p
        );

        const auto r = owner.first_row;

        const std::size_t c = cols > 4 ? 1 : 0;

        reference.initializeCell(
            r, c, CellState::Burning
        );
    }

    auto local = localize(reference, part);

    EnvironmentalRunner serial_runner(
        rows, cols,
        30.0, 30.0, 15.0,
        environment,
        SpreadParameters{}
    );

    MPIEnvironmentalRunner mpi_runner(
        part,
        30.0, 30.0, 15.0,
        localEnvironment(environment, part),
        SpreadParameters{},
        MPI_COMM_WORLD
    );

    compare(
        reference,
        serial_runner,
        local,
        mpi_runner
    );

    // Only the final rank receives invalid candidate weather.
    // Every rank must reject the same staged timestep.

    bool rejected = false;

    try {

        mpi_runner.step(
            local,
            [rank, size](std::uint32_t) {

                LocalWeather weather{};

                weather.relative_humidity =
                    rank == size - 1
                    ? std::numeric_limits<double>::quiet_NaN()
                    : 50.0;

                return weather;
            }
        );

    } catch (const std::invalid_argument&) {

        rejected = true;
    }

    check(
        rejected,
        "Collective weather rejection failed"
    );

    compare(
        reference,
        serial_runner,
        local,
        mpi_runner
    );

    for (std::size_t step = 0; step < 120; ++step) {

        const auto weather =
            [step](std::uint32_t target) {

                LocalWeather local_weather{};

                local_weather.east_grid =
                    static_cast<double>(target % 9) - 4.0;

                local_weather.north_grid =
                    static_cast<double>(step % 11) - 5.0;

                local_weather.relative_humidity =
                    20.0 +
                    static_cast<double>((target + step) % 60);

                return local_weather;
            };

        const auto expected = serial_runner.step(
            reference, weather, false
        );

        const auto actual = mpi_runner.step(
            local, weather
        );

        check(
            expected.newly_ignited == actual.newly_ignited,
            "Global ignition count mismatch"
        );

        check(
            expected.timestep == actual.timestep,
            "Returned timestep mismatch"
        );

        check(
            expected.elapsed_seconds == actual.elapsed_seconds,
            "Returned physical time mismatch"
        );

        compare(
            reference,
            serial_runner,
            local,
            mpi_runner
        );
    }

    if (rank == 0) {

        std::cout

            << "[PASS] Grid: " << rows << " x " << cols

            << " | Ranks: " << size

            << " | Timesteps: 120"

            << " | Exact numerical equivalence"

            << std::endl;
    }
}

void runBoundaryCase(
    int rank,
    int size,
    bool blocked
) {

    // Two rows per rank. For multi-rank cases,
    // global rows 1 and 2 belong to different ranks.

    const std::size_t rows =
        static_cast<std::size_t>(size) * 2 + (size == 1 ? 1 : 0);

    constexpr std::size_t cols = 5;

    const auto part = decomposeRows(
        rows, cols, size, rank
    );

    FireState reference(rows, cols);

    std::vector<EnvironmentalCell> environment(
        rows * cols,
        {1000.0, 1}
    );

    reference.initializeCell(
        1, 1, CellState::Burning
    );

    if (blocked) {

        reference.initializeCell(
            1, 2, CellState::NonBurnable
        );

        environment[1 * cols + 2].fuel = 6;
    }

    auto local = localize(reference, part);

    SpreadParameters parameters{};

    parameters.reference_rate = 0.5;
    parameters.maximum_rate = 1.0;

    EnvironmentalRunner serial_runner(
        rows, cols,
        10.0, 10.0, 20.0,
        environment,
        parameters
    );

    MPIEnvironmentalRunner mpi_runner(
        part,
        10.0, 10.0, 20.0,
        localEnvironment(environment, part),
        parameters,
        MPI_COMM_WORLD
    );

    const auto weather = [](std::uint32_t) {

        LocalWeather w{};

        w.east_grid = 4.0;
        w.north_grid = -4.0;
        w.relative_humidity = 50.0;

        return w;
    };

    const auto expected = serial_runner.step(
        reference, weather, false
    );

    const auto actual = mpi_runner.step(
        local, weather
    );

    check(
        expected.newly_ignited == actual.newly_ignited,
        "Boundary ignition count mismatch"
    );

    compare(
        reference,
        serial_runner,
        local,
        mpi_runner
    );

    // Southward cardinal edge crosses the rank boundary.

    check(
        reference.current().at(2, 1) ==
            CellState::Burning,
        "Expected cardinal propagation missing"
    );

    // Southeast diagonal must be blocked when one
    // intermediate cardinal cell is non-burnable.

    check(
        reference.current().at(2, 2) ==
            (blocked
                ? CellState::Unburned
                : CellState::Burning),
        "Incorrect diagonal boundary behaviour"
    );

    if (rank == 0) {

        std::cout

            << "[PASS] Boundary propagation"

            << " | Diagonal: "

            << (blocked ? "BLOCKED" : "ALLOWED")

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

        runGeneralCase(
            31, 37,
            rank, size
        );

        runGeneralCase(
            static_cast<std::size_t>(size),
            9,
            rank, size
        );

        runBoundaryCase(rank, size, false);
        runBoundaryCase(rank, size, true);

        MPI_Barrier(MPI_COMM_WORLD);

        if (rank == 0) {

            std::cout

                << "[PASS] Global weather-index mapping\n"

                << "[PASS] Collective invalid-weather rejection\n"

                << "[PASS] Persistent arrival records\n"

                << "[PASS] Eight directional progress values\n"

                << "[PASS] Global ignition accounting\n"

                << "ALL MPI ENVIRONMENTAL TESTS PASSED"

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
