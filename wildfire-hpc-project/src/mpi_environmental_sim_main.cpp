#include "PortableGrid.hpp"
#include "MPIEnvironmentalRunner.hpp"
#include "WeatherData.hpp"
#include "ScenarioConfig.hpp"

#include <mpi.h>

#include <algorithm>
#include <charconv>
#include <cstdint>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <sstream>
#include <string>
#include <system_error>
#include <utility>
#include <vector>

using namespace wildfire;

namespace {

void checkMPI(int result) {

    if (result != MPI_SUCCESS) {

        throw std::runtime_error(
            "MPI operation failed"
        );
    }
}

std::int64_t positiveInteger(
    const std::string& text
) {

    std::int64_t value = 0;

    const auto result = std::from_chars(

        text.data(),

        text.data() + text.size(),

        value
    );

    portableRequire(

        result.ec == std::errc{} &&

        result.ptr == text.data() + text.size() &&

        value > 0,

        "Expected positive integer argument"
    );

    return value;
}

template<typename T>
void writeDistributedArray(

    const std::string& path,

    const std::vector<T>& values,

    const RowPartition& part,

    MPI_Datatype datatype
) {

    portableRequire(

        values.size() == part.localCells() &&

        values.size() <=
            static_cast<std::size_t>(
                std::numeric_limits<int>::max()
            ),

        "Distributed output exceeds MPI count range"
    );

    MPI_File file;

    checkMPI(

        MPI_File_open(

            MPI_COMM_WORLD,

            path.c_str(),

            MPI_MODE_CREATE | MPI_MODE_WRONLY,

            MPI_INFO_NULL,

            &file
        )
    );

    const auto total_bytes =
        static_cast<MPI_Offset>(part.global_rows)
        * part.columns * sizeof(T);

    checkMPI(
        MPI_File_set_size(file, total_bytes)
    );

    const auto offset =
        static_cast<MPI_Offset>(part.first_row)
        * part.columns * sizeof(T);

    checkMPI(

        MPI_File_write_at_all(

            file,

            offset,

            values.data(),

            static_cast<int>(values.size()),

            datatype,

            MPI_STATUS_IGNORE
        )
    );

    checkMPI(MPI_File_close(&file));
}

std::uint64_t globalSum(
    std::uint64_t local
) {

    std::uint64_t total = 0;

    checkMPI(

        MPI_Allreduce(

            &local,

            &total,

            1,

            MPI_UINT64_T,

            MPI_SUM,

            MPI_COMM_WORLD
        )
    );

    return total;
}

double globalMaximum(double local) {

    double result = 0.0;

    checkMPI(

        MPI_Allreduce(

            &local,

            &result,

            1,

            MPI_DOUBLE,

            MPI_MAX,

            MPI_COMM_WORLD
        )
    );

    return result;
}

} // namespace

int main(int argc, char** argv) {

    MPI_Init(&argc, &argv);

    int rank = 0;
    int size = 0;

    MPI_Comm_rank(MPI_COMM_WORLD, &rank);
    MPI_Comm_size(MPI_COMM_WORLD, &size);

    try {

        bool explicit_scenario = false;
        std::string scenario_path;
        if (argc >= 3 && std::string(argv[argc - 2]) == "--scenario") {
            explicit_scenario = true;
            scenario_path = argv[argc - 1];
            argc -= 2;
        }
        portableRequire(
            argc == 6 || (argc == 7 && std::string(argv[6]).rfind("--", 0) != 0),
            "Usage: wildfire_mpi_environmental_sim "
            "<grid.bin> <weather.bin> "
            "<start_epoch> <duration_seconds> "
            "<timestep_seconds> [output_prefix] [--scenario <file>]"
        );

        // Rank zero is the only reader of the scenario file. Broadcast the
        // canonical round-trip representation, not a padded C++ struct.
        // Any validation failure follows the existing MPI_Abort error path.
        std::string canonical;
        if (rank == 0) {
            const auto selected = explicit_scenario
                ? loadScenario(scenario_path) : SpreadParameters{};
            std::ostringstream serialized;
            writeScenario(serialized, selected);
            canonical = serialized.str();
            portableRequire(!canonical.empty() && canonical.size() <= 4096,
                            "Invalid canonical scenario length");
        }
        int length = static_cast<int>(canonical.size());
        checkMPI(MPI_Bcast(&length, 1, MPI_INT, 0, MPI_COMM_WORLD));
        portableRequire(length > 0 && length <= 4096,
                        "Invalid broadcast scenario length");
        canonical.resize(static_cast<std::size_t>(length));
        checkMPI(MPI_Bcast(canonical.data(), length, MPI_CHAR, 0, MPI_COMM_WORLD));
        std::istringstream scenario_stream(canonical);
        const auto parameters = parseScenario(scenario_stream);

        const auto start = positiveInteger(argv[3]);

        const auto duration = positiveInteger(argv[4]);

        const auto dt = positiveInteger(argv[5]);

        portableRequire(

            duration % dt == 0 &&

            start <=
                std::numeric_limits<std::int64_t>::max()
                    - duration,

            "Invalid simulation time interval"
        );

        const auto steps = duration / dt;

        portableRequire(

            steps <=
                std::numeric_limits<ArrivalTime>::max(),

            "Arrival timestep range exceeded"
        );

        checkMPI(MPI_Barrier(MPI_COMM_WORLD));

        const double setup_start = MPI_Wtime();

        std::ifstream input(
            argv[1],
            std::ios::binary
        );

        portableRequire(
            input.is_open(),
            "Cannot open portable input grid"
        );

        const auto header =
            readPortableHeader(input);

        const auto part =
            decomposeRows(

                static_cast<std::size_t>(header.rows),

                static_cast<std::size_t>(header.cols),

                size,

                rank
            );

        const auto n = part.localCells();

        const std::uint64_t first =
            static_cast<std::uint64_t>(part.first_row)
            * part.columns;

        std::vector<std::uint8_t> states(n);

        std::vector<std::uint8_t> fuels(n);

        std::vector<double> elevations(n);

        readPortableArray(

            input,

            portable_header_bytes + first,

            states.data(),

            n
        );

        readPortableArray(

            input,

            portable_header_bytes +
                header.cells() + first,

            fuels.data(),

            n
        );

        readPortableArray(

            input,

            portable_header_bytes +
                2 * header.cells() + 8 * first,

            elevations.data(),

            n
        );

        input.close();

        FireState fire(

            part.local_rows,

            part.columns
        );

        std::vector<EnvironmentalCell> environment(n);

        std::uint64_t local_initial = 0;

        std::uint64_t local_unburned = 0;

        std::uint64_t local_excluded = 0;

        std::uint64_t local_nonburnable = 0;

        for (std::size_t i = 0; i < n; ++i) {

            const auto state =
                static_cast<CellState>(states[i]);

            portableRequire(

                state == CellState::Unburned ||

                state == CellState::Burning ||

                state == CellState::NonBurnable ||

                state == CellState::Excluded,

                "Unexpected initial geographical state"
            );

            fire.initializeCell(

                i / part.columns,

                i % part.columns,

                state
            );

            environment[i] = {

                elevations[i],

                fuels[i]
            };

            local_initial +=
                state == CellState::Burning;

            local_unburned +=
                state == CellState::Unburned;

            local_excluded +=
                state == CellState::Excluded;

            local_nonburnable +=
                state == CellState::NonBurnable;
        }

        // Initial states remain available for final
        // barrier and historical-ignition audits.

        std::vector<std::uint8_t>().swap(fuels);

        std::vector<double>().swap(elevations);

        const auto weather =
            WeatherData::load(argv[2]);

        portableRequire(

            weather.rows() == header.rows &&

            weather.cols() == header.cols &&

            weather.firstTimestamp() <= start &&

            weather.lastTimestamp() >= start + duration,

            "Weather coverage mismatch"
        );

        // Validate mappings against owned domain cells.

        for (std::size_t i = 0; i < n; ++i) {

            const bool expected =
                states[i] != static_cast<std::uint8_t>(
                    CellState::Excluded
                );

            portableRequire(

                weather.hasMapping(
                    static_cast<std::uint32_t>(first + i)
                ) == expected,

                "Weather-domain mapping mismatch"
            );
        }

        const auto initial = globalSum(local_initial);

        const auto unburned = globalSum(local_unburned);

        const auto excluded = globalSum(local_excluded);

        const auto nonburnable =
            globalSum(local_nonburnable);

        portableRequire(

            initial > 0 &&

            initial + unburned + excluded + nonburnable
                == header.cells() &&

            weather.mappedCells()
                == header.cells() - excluded,

            "Global initial state accounting mismatch"
        );

        MPIEnvironmentalRunner runner(

            part,

            header.pixel_width,

            header.pixel_height,

            static_cast<double>(dt),

            std::move(environment),

            parameters,

            MPI_COMM_WORLD
        );

        const double setup_seconds =
            globalMaximum(
                MPI_Wtime() - setup_start
            );

        if (rank == 0) {

            std::cout

                << std::fixed << std::setprecision(6)

                << "========== MPI CONFIGURATION ==========\n"

                << "MPI ranks: " << size << '\n'

                << "Rows: " << header.rows << '\n'

                << "Columns: " << header.cols << '\n'

                << "Total cells: " << header.cells() << '\n'

                << "Initial burning: " << initial << '\n'

                << "Initial unburned: " << unburned << '\n'

                << "Excluded: " << excluded << '\n'

                << "Non-burnable: " << nonburnable << '\n'

                << "Requested steps: " << steps << '\n'

                << "Timestep seconds: " << dt << '\n'

                << "[PASS] Complete weather-domain mapping"

                << std::endl;
            std::cout << "Scenario parameters: "
                      << (explicit_scenario ? "explicit" : "legacy defaults") << '\n';
            writeScenario(std::cout, parameters);
            std::cout.flush();
        }

        checkMPI(MPI_Barrier(MPI_COMM_WORLD));

        const double simulation_start = MPI_Wtime();

        double snapshot_seconds = 0.0;

        double propagation_seconds = 0.0;

        std::uint64_t total_new = 0;

        for (std::int64_t k = 1; k <= steps; ++k) {

            const auto timestamp =
                start + (k - 1) * dt;

            const double snapshot_start = MPI_Wtime();

            const auto snapshot =
                weather.snapshot(timestamp);

            snapshot_seconds +=
                MPI_Wtime() - snapshot_start;

            const double propagation_start = MPI_Wtime();

            const auto result = runner.step(

                fire,

                [&](std::uint32_t target) {

                    return weather.sample(
                        target,
                        snapshot
                    );
                }
            );

            propagation_seconds +=
                MPI_Wtime() - propagation_start;

            portableRequire(

                result.timestep ==
                    static_cast<std::size_t>(k) &&

                result.elapsed_seconds ==
                    static_cast<double>(k)
                    * static_cast<double>(dt) &&

                result.newly_ignited <=
                    unburned - total_new,

                "Distributed timestep accounting mismatch"
            );

            total_new += result.newly_ignited;

            if (

                rank == 0 &&

                (k == 1 || k % 10 == 0 || k == steps)

            ) {

                std::cout

                    << "Step: " << k

                    << " | Newly ignited: "
                    << result.newly_ignited

                    << " | Total reached: "
                    << initial + total_new

                    << std::endl;
            }
        }

        const double simulation_seconds =
            globalMaximum(
                MPI_Wtime() - simulation_start
            );

        const double max_snapshot =
            globalMaximum(snapshot_seconds);

        const double max_propagation =
            globalMaximum(propagation_seconds);

        // Verify local barriers, original ignitions
        // and persistent arrival-time records.

        const double audit_start = MPI_Wtime();

        std::uint64_t local_final = 0;

        std::uint64_t local_final_unburned = 0;

        for (std::size_t i = 0; i < n; ++i) {

            const auto row = i / part.columns;

            const auto col = i % part.columns;

            const auto state =
                fire.current().at(row, col);

            const auto arrival =
                fire.arrivalAt(row, col);

            const auto original =
                static_cast<CellState>(states[i]);

            if (original == CellState::Excluded) {

                portableRequire(

                    state == CellState::Excluded &&

                    arrival == FireState::Excluded,

                    "Excluded cell changed"
                );

            } else if (
                original == CellState::NonBurnable
            ) {

                portableRequire(

                    state == CellState::NonBurnable &&

                    arrival == FireState::NonBurnable,

                    "Non-burnable cell changed"
                );

            } else if (
                original == CellState::Burning
            ) {

                portableRequire(

                    state == CellState::Burning &&

                    arrival == 0,

                    "Historical ignition changed"
                );

            } else {

                portableRequire(

                    (
                        state == CellState::Unburned &&
                        arrival == FireState::Unreached
                    )

                    ||

                    (
                        state == CellState::Burning &&
                        arrival > 0 &&
                        arrival <= steps
                    ),

                    "Invalid final fire state or arrival"
                );
            }

            local_final +=
                state == CellState::Burning;

            local_final_unburned +=
                state == CellState::Unburned;
        }

        const auto final_burning =
            globalSum(local_final);

        const auto final_unburned =
            globalSum(local_final_unburned);

        portableRequire(

            final_burning == initial + total_new &&

            final_unburned == unburned - total_new,

            "Final global state accounting mismatch"
        );

        const double audit_seconds =
            globalMaximum(
                MPI_Wtime() - audit_start
            );

        double output_seconds = 0.0;

        if (argc == 7) {

            const double output_start = MPI_Wtime();

            std::vector<std::int32_t> arrivals(n);

            for (std::size_t i = 0; i < n; ++i) {

                const auto row = i / part.columns;

                const auto col = i % part.columns;

                states[i] = static_cast<std::uint8_t>(
                    fire.current().at(row, col)
                );

                arrivals[i] =
                    fire.arrivalAt(row, col);
            }

            const std::string prefix = argv[6];

            writeDistributedArray(

                prefix + "_state.bin",

                states,

                part,

                MPI_UINT8_T
            );

            writeDistributedArray(

                prefix + "_arrival.bin",

                arrivals,

                part,

                MPI_INT32_T
            );

            output_seconds =
                globalMaximum(
                    MPI_Wtime() - output_start
                );
        }

        if (rank == 0) {

            std::cout

                << "\n========== MPI CORRECTNESS ==========\n"

                << "[PASS] Geographical barriers preserved\n"

                << "[PASS] Historical ignitions preserved\n"

                << "[PASS] Persistent arrival validity\n"

                << "[PASS] Global state accounting\n"

                << "\n========== EXECUTION SUMMARY ==========\n"

                << "MPI ranks: " << size << '\n'

                << "Initial burning cells: " << initial << '\n'

                << "Newly ignited cells: " << total_new << '\n'

                << "Final burning cells: "
                << final_burning << '\n'

                << "Final unburned cells: "
                << final_unburned << '\n'

                << "Completed updates: "
                << fire.timestep() << '\n'

                << "Elapsed physical seconds: "
                << runner.elapsedSeconds() << '\n'

                << "Setup seconds: "
                << setup_seconds << '\n'

                << "Weather snapshot seconds: "
                << max_snapshot << '\n'

                << "Propagation seconds: "
                << max_propagation << '\n'

                << "Simulation loop seconds: "
                << simulation_seconds << '\n'

                << "Final audit seconds: "
                << audit_seconds << '\n'

                << "Output seconds: "
                << output_seconds << '\n'

                << "Physical model calibration: EXPERIMENTAL\n"

                << "MPI HISTORICAL ENVIRONMENTAL SIMULATION PASSED"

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
