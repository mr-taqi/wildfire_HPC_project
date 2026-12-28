#include "MPIEnvironmentalRunner.hpp"

#include <mpi.h>

#include <cmath>
#include <cstdint>
#include <iomanip>
#include <iostream>
#include <stdexcept>
#include <utility>
#include <vector>

using namespace wildfire;

int main(int argc, char** argv) {

    MPI_Init(&argc, &argv);

    int rank = 0;
    int processes = 0;

    MPI_Comm_rank(MPI_COMM_WORLD, &rank);
    MPI_Comm_size(MPI_COMM_WORLD, &processes);

    try {

        constexpr std::size_t local_rows = 512;
        constexpr std::size_t columns = 1024;
        constexpr std::size_t updates = 60;

        constexpr double dt = 30.0;

        const auto part = decomposeRows(
            local_rows * processes,
            columns,
            processes,
            rank
        );

        FireState fire(part.local_rows, columns);

        std::vector<EnvironmentalCell> environment(
            part.localCells()
        );

        for (std::size_t r = 0; r < part.local_rows; ++r) {

            for (std::size_t c = 0; c < columns; ++c) {

                const auto i = r * columns + c;

                const bool excluded =
                    r == 0 || r == local_rows - 1;

                const bool ignition =
                    r == 256 &&
                    (
                        c == 128 ||
                        c == 384 ||
                        c == 640 ||
                        c == 896
                    );

                environment[i] = {

                    1000.0 + 0.02 * r + 0.01 * c,

                    static_cast<std::uint8_t>(
                        excluded ? 0 : 1 + (r + c) % 5
                    )
                };

                fire.initializeCell(
                    r,
                    c,
                    excluded
                        ? CellState::Excluded
                        : ignition
                            ? CellState::Burning
                            : CellState::Unburned
                );
            }
        }

        MPIEnvironmentalRunner runner(

            part,

            30.0,

            30.0,

            dt,

            std::move(environment),

            SpreadParameters{},

            MPI_COMM_WORLD
        );

        const auto weather = [](std::uint32_t) {

            LocalWeather value{};

            value.east_grid = 3.0;

            value.north_grid = 2.0;

            value.wind_speed = std::hypot(3.0, 2.0);

            value.relative_humidity = 40.0;

            return value;
        };

        MPI_Barrier(MPI_COMM_WORLD);

        const double start = MPI_Wtime();

        std::uint64_t newly_ignited = 0;

        for (std::size_t step = 0; step < updates; ++step) {

            const auto result = runner.step(fire, weather);

            newly_ignited += result.newly_ignited;

        }

        const double elapsed = MPI_Wtime() - start;

        double maximum_elapsed = 0.0;

        MPI_Allreduce(
            &elapsed,
            &maximum_elapsed,
            1,
            MPI_DOUBLE,
            MPI_MAX,
            MPI_COMM_WORLD
        );

        std::uint64_t local_reached = 0;

        for (std::size_t r = 0; r < part.local_rows; ++r) {

            for (std::size_t c = 0; c < columns; ++c) {

                const auto state = fire.current().at(r, c);

                const auto arrival = fire.arrivalAt(r, c);

                if (r == 0 || r == local_rows - 1) {

                    if (
                        state != CellState::Excluded ||
                        arrival != FireState::Excluded
                    ) {

                        throw std::runtime_error(
                            "Excluded boundary changed"
                        );
                    }
                }

                if (state == CellState::Burning) {

                    if (
                        arrival < 0 ||
                        arrival > static_cast<ArrivalTime>(updates)
                    ) {

                        throw std::runtime_error(
                            "Invalid arrival record"
                        );
                    }

                    ++local_reached;
                }
            }
        }

        std::uint64_t global_reached = 0;

        std::uint64_t minimum_reached = 0;

        std::uint64_t maximum_reached = 0;

        MPI_Allreduce(
            &local_reached,
            &global_reached,
            1,
            MPI_UINT64_T,
            MPI_SUM,
            MPI_COMM_WORLD
        );

        MPI_Allreduce(
            &local_reached,
            &minimum_reached,
            1,
            MPI_UINT64_T,
            MPI_MIN,
            MPI_COMM_WORLD
        );

        MPI_Allreduce(
            &local_reached,
            &maximum_reached,
            1,
            MPI_UINT64_T,
            MPI_MAX,
            MPI_COMM_WORLD
        );

        if (

            minimum_reached != maximum_reached ||

            global_reached !=
                4ULL * processes + newly_ignited ||

            fire.timestep() != updates ||

            runner.elapsedSeconds() != updates * dt

        ) {

            throw std::runtime_error(
                "Weak scaling numerical accounting failed"
            );
        }

        if (rank == 0) {

            std::cout

                << std::fixed << std::setprecision(6)

                << "MPI ranks: " << processes << '\n'

                << "Cells per rank: "
                << part.localCells() << '\n'

                << "Global cells: "
                << part.global_rows * columns << '\n'

                << "Completed updates: " << updates << '\n'

                << "Reached cells per rank: "
                << minimum_reached << '\n'

                << "Global reached cells: "
                << global_reached << '\n'

                << "Propagation seconds: "
                << maximum_elapsed << '\n'

                << "MPI WEAK SCALING TEST PASSED"

                << std::endl;
        }

        MPI_Finalize();

        return 0;

    } catch (const std::exception& error) {

        std::cerr

            << "Rank " << rank

            << ": " << error.what()

            << std::endl;

        MPI_Abort(MPI_COMM_WORLD, 1);

        return 1;
    }
}
