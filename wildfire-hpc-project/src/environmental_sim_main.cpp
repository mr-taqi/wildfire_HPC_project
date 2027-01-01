#include "GeoInitialization.hpp"
#include "GeoRaster.hpp"
#include "GeoOutput.hpp"
#include "HistoricalIgnition.hpp"
#include "WeatherData.hpp"
#include "EnvironmentalRunner.hpp"
#include "ScenarioConfig.hpp"

#include <charconv>
#include <chrono>
#include <cstddef>
#include <cstdint>
#include <cstdlib>

#ifdef WILDFIRE_HAS_OPENMP
#include <omp.h>
#endif
#include <iomanip>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <string>
#include <system_error>
#include <utility>

namespace {

using namespace wildfire;
using Clock = std::chrono::steady_clock;

void require(bool condition, const char* message) {

    if (!condition) {
        throw std::runtime_error(message);
    }
}

bool useOpenMP() {

    const char* raw =
        std::getenv("WILDFIRE_EXECUTION_MODE");

    const std::string mode =
        raw == nullptr ? "sequential" : raw;

    require(
        mode == "sequential" || mode == "openmp",
        "Invalid WILDFIRE_EXECUTION_MODE"
    );

    if (mode == "openmp") {

#ifndef WILDFIRE_HAS_OPENMP
        throw std::runtime_error(
            "Executable was built without OpenMP"
        );
#endif

        return true;
    }

    return false;
}


std::int64_t parsePositiveInteger(
    const std::string& text
) {

    std::int64_t value = 0;

    const auto result = std::from_chars(
        text.data(),
        text.data() + text.size(),
        value
    );

    require(
        result.ec == std::errc{} &&
        result.ptr == text.data() + text.size() &&
        value > 0,
        "Expected positive integer argument"
    );

    return value;
}

struct StateCounts {

    std::size_t unburned = 0;
    std::size_t burning = 0;
    std::size_t nonburnable = 0;
    std::size_t excluded = 0;
    std::size_t zero_arrivals = 0;
};

StateCounts auditFireState(
    const FireState& fire,
    const ByteRaster& fuel,
    const ByteRaster& domain
) {

    StateCounts counts;

    const auto& grid = fire.current();

    require(
        grid.rows() == fuel.metadata.rows &&
        grid.cols() == fuel.metadata.cols,
        "Fire grid dimensions mismatch"
    );

    std::size_t index = 0;

    for (std::size_t row = 0;
         row < grid.rows(); ++row) {

        for (std::size_t col = 0;
             col < grid.cols(); ++col, ++index) {

            const auto r =
                static_cast<std::ptrdiff_t>(row);

            const auto c =
                static_cast<std::ptrdiff_t>(col);

            const auto state = grid.at(r, c);

            const auto arrival =
                fire.arrivalAt(r, c);

            const auto expected =
                classifyGeographicalCell(
                    fuel.values[index],
                    domain.values[index]
                );

            if (expected == CellState::Excluded) {

                require(
                    state == CellState::Excluded &&
                    arrival == FireState::Excluded,
                    "Excluded cell state changed"
                );

                ++counts.excluded;

                continue;
            }

            if (expected == CellState::NonBurnable) {

                require(
                    state == CellState::NonBurnable &&
                    arrival == FireState::NonBurnable,
                    "Non-burnable cell state changed"
                );

                ++counts.nonburnable;

                continue;
            }

            if (state == CellState::Unburned) {

                require(
                    arrival == FireState::Unreached,
                    "Unburned arrival sentinel mismatch"
                );

                ++counts.unburned;

            } else if (state == CellState::Burning) {

                require(
                    arrival >= 0 &&
                    static_cast<std::size_t>(arrival)
                        <= fire.timestep(),
                    "Invalid burning arrival timestep"
                );

                ++counts.burning;

                if (arrival == 0) {
                    ++counts.zero_arrivals;
                }

            } else {

                throw std::runtime_error(
                    "Unexpected state in persistent model"
                );
            }
        }
    }

    require(
        counts.unburned +
        counts.burning +
        counts.nonburnable +
        counts.excluded == grid.size(),
        "Fire state accounting mismatch"
    );

    return counts;
}

void printCounts(
    const char* label,
    const StateCounts& counts
) {

    std::cout
        << "\n" << label << '\n'
        << "Unburned: " << counts.unburned << '\n'
        << "Burning: " << counts.burning << '\n'
        << "Non-burnable: " << counts.nonburnable << '\n'
        << "Excluded: " << counts.excluded << '\n'
        << "Zero-arrival cells: "
        << counts.zero_arrivals << '\n';
}

double seconds(
    Clock::time_point start,
    Clock::time_point end
) {

    return std::chrono::duration<double>(
        end - start
    ).count();
}

} // namespace

int main(int argc, char* argv[]) {

    using namespace wildfire;

    try {
        SpreadParameters parameters{};
        bool explicit_scenario = false;
        if (argc >= 3 && std::string(argv[argc - 2]) == "--scenario") {
            parameters = loadScenario(argv[argc - 1]);
            explicit_scenario = true;
            argc -= 2;
        }
        if (argc != 9 && (argc != 10 || std::string(argv[9]).rfind("--", 0) == 0)) {

            std::cerr
                << "Usage: wildfire_environmental_sim "
                << "<fuel> <domain> <elevation> "
                << "<weather.bin> <ignitions.csv> "
                << "<start_epoch> <duration_seconds> "
                << "<timestep_seconds> [output_directory] [--scenario <file>]\n";

            return 1;
        }

        const bool parallel = useOpenMP();

        int actual_threads = 1;

#ifdef WILDFIRE_HAS_OPENMP
        if (parallel) {

            omp_set_dynamic(0);

            #pragma omp parallel
            {
                #pragma omp single
                actual_threads = omp_get_num_threads();
            }
        }
#endif

        const auto start_epoch =
            parsePositiveInteger(argv[6]);

        const auto duration =
            parsePositiveInteger(argv[7]);

        const auto dt =
            parsePositiveInteger(argv[8]);

        require(
            duration % dt == 0,
            "Duration must be divisible by timestep"
        );

        require(
            start_epoch <=
                std::numeric_limits<std::int64_t>::max()
                - duration,
            "Historical timestamp overflow"
        );

        const auto end_epoch =
            start_epoch + duration;

        const auto requested_steps =
            duration / dt;

        require(
            requested_steps <=
                std::numeric_limits<ArrivalTime>::max(),
            "Requested steps exceed arrival range"
        );

        const auto steps =
            static_cast<std::size_t>(requested_steps);

        std::cout << std::fixed
                  << std::setprecision(6);

        std::cout
            << "========== SIMULATION CONFIGURATION ==========\n"
            << "Start epoch: " << start_epoch << '\n'
            << "End epoch: " << end_epoch << '\n'
            << "Duration seconds: " << duration << '\n'
            << "Timestep seconds: " << dt << '\n'
            << "Requested updates: " << steps << '\n'
            << "Execution mode: "
            << (parallel ? "OPENMP" : "SEQUENTIAL")
            << '\n'
            << "Configured team size: "
            << actual_threads << '\n'
            << "Weather sampling: interval beginning\n"
            << "Scenario parameters: "
            << (explicit_scenario ? "explicit" : "legacy defaults") << '\n';
        writeScenario(std::cout, parameters);

        const auto setup_start = Clock::now();

        const auto fuel = readByteRaster(argv[1]);

        const auto domain = readByteRaster(argv[2]);

        const auto elevation =
            readInt16Raster(argv[3]);

        auto geography =
            initializeGeographicalEnvironment(
                fuel,
                domain,
                elevation
            );

        const auto weather =
            WeatherData::load(argv[4]);

        require(
            weather.rows() == fuel.metadata.rows &&
            weather.cols() == fuel.metadata.cols,
            "Weather dimensions differ from geography"
        );

        require(
            weather.firstTimestamp() <= start_epoch &&
            weather.lastTimestamp() >= end_epoch,
            "Requested interval outside weather coverage"
        );

        std::size_t mapped = 0;

        for (std::size_t i = 0;
             i < domain.values.size(); ++i) {

            if (domain.values[i] == 0) {
                continue;
            }

            require(
                domain.values[i] == 1,
                "Invalid domain value"
            );

            require(
                mapped < weather.mappedCells() &&
                weather.mappedCellAt(mapped) == i,
                "Weather-domain mapping mismatch"
            );

            ++mapped;
        }

        require(
            mapped == weather.mappedCells(),
            "Unexpected additional weather mappings"
        );

        std::cout
            << "[PASS] Complete weather-domain mapping\n";

        const auto ignitions =
            loadHistoricalIgnitions(argv[5]);

        require(
            !ignitions.empty(),
            "No historical ignitions supplied"
        );

        initializeHistoricalIgnitions(
            geography.fire,
            ignitions
        );

        auto& fire = geography.fire;

        const auto initial =
            auditFireState(fire, fuel, domain);

        require(
            fire.timestep() == 0 &&
            initial.burning == ignitions.size() &&
            initial.zero_arrivals == ignitions.size(),
            "Incorrect historical ignition initialization"
        );

        std::cout
            << "\n========== INITIAL GEOGRAPHICAL STATE ==========\n"
            << "Rows: " << fuel.metadata.rows << '\n'
            << "Columns: " << fuel.metadata.cols << '\n'
            << "Total cells: " << fire.current().size() << '\n'
            << "Weather mapped cells: " << mapped << '\n'
            << "Historical ignitions: " << ignitions.size() << '\n';

        printCounts("Initial state counts:", initial);

        EnvironmentalRunner runner(
            fuel.metadata.rows,
            fuel.metadata.cols,
            geography.pixel_width,
            geography.pixel_height,
            static_cast<double>(dt),
            std::move(geography.environment),
            parameters
        );

        const auto setup_end = Clock::now();

        std::cout
            << "\n========== PHYSICAL PROPAGATION ==========\n";

        std::size_t total_newly_ignited = 0;

        double snapshot_runtime = 0.0;
        double propagation_runtime = 0.0;

        const auto simulation_start = Clock::now();

        for (std::size_t k = 1; k <= steps; ++k) {

            const auto timestamp =
                start_epoch +
                static_cast<std::int64_t>(k - 1) * dt;

            const auto snapshot_start = Clock::now();

            const auto snapshot =
                weather.snapshot(timestamp);

            const auto snapshot_end = Clock::now();

            snapshot_runtime += seconds(
                snapshot_start,
                snapshot_end
            );

            require(
                snapshot.timestamp() == timestamp,
                "Incorrect historical weather snapshot"
            );

            const auto step_start = Clock::now();

            const auto result = runner.step(
                fire,
                [&](std::uint32_t cell) {

                    return weather.sample(
                        cell,
                        snapshot
                    );
                },
                parallel
            );

            const auto step_end = Clock::now();

            propagation_runtime += seconds(
                step_start,
                step_end
            );

            require(
                result.timestep == k &&
                fire.timestep() == k,
                "Physical timestep mismatch"
            );

            require(
                result.elapsed_seconds ==
                    static_cast<double>(k) *
                    static_cast<double>(dt),
                "Physical elapsed time mismatch"
            );

            require(
                result.newly_ignited <=
                    initial.unburned -
                    total_newly_ignited,
                "Invalid newly ignited count"
            );

            total_newly_ignited +=
                result.newly_ignited;

            if (k == 1 ||
                k % 10 == 0 ||
                k == steps) {

                std::cout
                    << "Step: " << k
                    << " | Weather epoch: "
                    << timestamp
                    << " | Elapsed: "
                    << result.elapsed_seconds
                    << " s | Newly ignited: "
                    << result.newly_ignited
                    << " | Total reached: "
                    << initial.burning +
                        total_newly_ignited
                    << " | Step runtime: "
                    << seconds(step_start, step_end)
                    << " s"
                    << std::endl;
            }
        }

        const auto simulation_end = Clock::now();

        const auto audit_start = Clock::now();

        const auto final =
            auditFireState(fire, fuel, domain);

        printCounts("Final state counts:", final);

        require(
            fire.timestep() == steps,
            "Unexpected final timestep"
        );

        require(
            runner.elapsedSeconds() ==
                static_cast<double>(duration),
            "Unexpected final physical time"
        );

        require(
            final.nonburnable == initial.nonburnable &&
            final.excluded == initial.excluded,
            "Geographical barrier population changed"
        );

        require(
            final.burning ==
                initial.burning + total_newly_ignited &&
            final.unburned ==
                initial.unburned - total_newly_ignited,
            "Cumulative ignition accounting mismatch"
        );

        require(
            final.zero_arrivals == initial.zero_arrivals,
            "Original ignition arrival count changed"
        );

        for (const auto& cell : ignitions) {

            require(
                fire.current().at(cell.row, cell.col)
                    == CellState::Burning &&
                fire.arrivalAt(cell.row, cell.col) == 0,
                "Original ignition state changed"
            );
        }

        const auto audit_end = Clock::now();

        double output_runtime = 0.0;

        if (argc == 10) {

            std::cout
                << "\n========== PHYSICAL GEOGRAPHICAL OUTPUT ==========\n";

            const auto output_start = Clock::now();

            writeSimulationOutputs(
                fire,
                fuel.metadata,
                argv[9],
                runner.timestepSeconds()
            );

            const auto output_end = Clock::now();

            output_runtime = seconds(
                output_start,
                output_end
            );
        }


        std::cout
            << "\n========== CORRECTNESS SUMMARY ==========\n"
            << "[PASS] Geographical barriers preserved\n"
            << "[PASS] State accounting\n"
            << "[PASS] Arrival timestep validity\n"
            << "[PASS] Persistent historical ignitions\n"
            << "[PASS] Cumulative ignition accounting\n"
            << "[PASS] Physical elapsed time\n";

        std::cout
            << "\n========== EXECUTION SUMMARY ==========\n"
            << "Initial burning cells: "
            << initial.burning << '\n'
            << "Newly ignited cells: "
            << total_newly_ignited << '\n'
            << "Final burning cells: "
            << final.burning << '\n'
            << "Final unburned cells: "
            << final.unburned << '\n'
            << "Completed updates: "
            << fire.timestep() << '\n'
            << "Elapsed physical seconds: "
            << runner.elapsedSeconds() << '\n'
            << "Setup seconds: "
            << seconds(setup_start, setup_end) << '\n'
            << "Weather snapshot seconds: "
            << snapshot_runtime << '\n'
            << "Propagation seconds: "
            << propagation_runtime << '\n'
            << "Simulation loop seconds: "
            << seconds(
                simulation_start,
                simulation_end
            ) << '\n'
            << "Final audit seconds: "
            << seconds(audit_start, audit_end) << '\n'
            << "Geographical output enabled: "
            << (argc == 10 ? "YES" : "NO") << '\n'
            << "Geographical output seconds: "
            << output_runtime << '\n'
            << "Physical model calibration: EXPERIMENTAL\n"
            << "\nHISTORICAL ENVIRONMENTAL SIMULATION PASSED\n";

        return 0;

    } catch (const std::exception& error) {

        std::cerr
            << "ERROR: "
            << error.what()
            << '\n';

        return 1;
    }
}
