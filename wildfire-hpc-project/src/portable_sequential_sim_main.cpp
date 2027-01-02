#include "EnvironmentalRunner.hpp"
#include "PortableGrid.hpp"
#include "ScenarioConfig.hpp"
#include "WeatherData.hpp"
#include "WeatherPerturbation.hpp"

#include <charconv>
#include <chrono>
#include <cstdint>
#include <cstdlib>
#ifdef WILDFIRE_HAS_OPENMP
#include <omp.h>
#endif
#include <fstream>
#include <iomanip>
#include <iostream>
#include <limits>
#include <memory>
#include <stdexcept>
#include <string>
#include <system_error>
#include <utility>
#include <vector>

using namespace wildfire;
namespace {
using Clock = std::chrono::steady_clock;

double seconds(Clock::time_point start) {
    return std::chrono::duration<double>(Clock::now() - start).count();
}

std::int64_t positiveInteger(const std::string& text) {
    std::int64_t value = 0;
    const auto result = std::from_chars(text.data(), text.data() + text.size(), value);
    portableRequire(result.ec == std::errc{} &&
                    result.ptr == text.data() + text.size() && value > 0,
                    "Expected positive integer argument");
    return value;
}

template<class T>
void writeArray(const std::string& path, const std::vector<T>& values) {
    std::ifstream exists(path, std::ios::binary);
    portableRequire(!exists.good(), "Refusing to overwrite output array");
    std::ofstream output(path, std::ios::binary);
    portableRequire(output.is_open(), "Cannot create output array");
    for (const auto value : values) writePortableScalar(output, value);
    output.close();
    portableRequire(static_cast<bool>(output), "Output array write failed");
}
}

int main(int argc, char** argv) {
    try {
        SpreadParameters parameters{};
        WeatherPerturbationParameters weather_parameters{};
        bool explicit_scenario = false;
        bool explicit_weather = false;
        // Keep the positional contract; consume trailing option/value pairs.
        int positional = 6;
        if (argc > positional && std::string(argv[positional]).rfind("--", 0) != 0)
            ++positional;
        portableRequire(argc >= positional && (argc - positional) % 2 == 0,
            "Usage: wildfire_portable_sequential_sim <grid.bin> <weather.bin> "
            "<start_epoch> <duration_seconds> <timestep_seconds> [output_prefix] "
            "[--scenario <file>] [--weather-perturbation <file>]");
        for (int i = positional; i < argc; i += 2) {
            const std::string option = argv[i];
            const std::string value = argv[i + 1];
            portableRequire(!value.empty() && value.rfind("--", 0) != 0,
                            "Expected configuration file path");
            if (option == "--scenario") {
                portableRequire(!explicit_scenario, "Duplicate --scenario");
                parameters = loadScenario(value);
                explicit_scenario = true;
            } else if (option == "--weather-perturbation") {
                portableRequire(!explicit_weather, "Duplicate --weather-perturbation");
                weather_parameters = loadWeatherPerturbation(value);
                explicit_weather = true;
            } else {
                throw std::invalid_argument("Unknown option: " + option);
            }
        }
        argc = positional;
        const WeatherPerturbation perturbation(weather_parameters);
        const char* raw_mode = std::getenv("WILDFIRE_EXECUTION_MODE");
        const std::string mode = raw_mode == nullptr ? "sequential" : raw_mode;
        portableRequire(mode == "sequential" || mode == "openmp", "Invalid WILDFIRE_EXECUTION_MODE");
        const bool parallel = mode == "openmp";
        portableRequire(!parallel || !explicit_weather,
                        "Explicit weather perturbations currently require sequential execution");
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
#else
        portableRequire(!parallel, "Executable was built without OpenMP");
#endif
        const auto start = positiveInteger(argv[3]);
        const auto duration = positiveInteger(argv[4]);
        const auto dt = positiveInteger(argv[5]);
        portableRequire(duration % dt == 0 &&
            start <= std::numeric_limits<std::int64_t>::max() - duration,
            "Invalid simulation time interval");
        const auto steps = duration / dt;
        portableRequire(steps <= std::numeric_limits<ArrivalTime>::max(),
                        "Arrival timestep range exceeded");

        const auto setup_start = Clock::now();
        std::ifstream input(argv[1], std::ios::binary);
        portableRequire(input.is_open(), "Cannot open portable grid");
        const auto header = readPortableHeader(input);
        portableRequire(header.cells() > 0 &&
            header.cells() <= std::numeric_limits<std::uint32_t>::max(),
            "Grid exceeds cell index range");
        const auto n = static_cast<std::size_t>(header.cells());

        std::vector<std::uint8_t> original(n), fuels(n);
        std::vector<double> elevations(n);
        readPortableArray(input, portable_header_bytes, original.data(), n);
        readPortableArray(input, portable_header_bytes + header.cells(), fuels.data(), n);
        readPortableArray(input, portable_header_bytes + 2 * header.cells(),
                          elevations.data(), n);
        input.close();

        std::uint64_t initial = 0, unburned = 0, excluded = 0, nonburnable = 0;
        std::vector<EnvironmentalCell> environment(n);
        auto fire = std::make_unique<FireState>(header.rows, header.cols);
        for (std::size_t i = 0; i < n; ++i) {
            const auto state = static_cast<CellState>(original[i]);
            portableRequire(state == CellState::Unburned ||
                            state == CellState::Burning ||
                            state == CellState::Excluded ||
                            state == CellState::NonBurnable,
                            "Unexpected initial geographical state");
            fire->initializeCell(i / header.cols, i % header.cols, state);
            environment[i] = {elevations[i], fuels[i]};
            initial += state == CellState::Burning;
            unburned += state == CellState::Unburned;
            excluded += state == CellState::Excluded;
            nonburnable += state == CellState::NonBurnable;
        }
        std::vector<std::uint8_t>().swap(fuels);
        std::vector<double>().swap(elevations);

        const auto weather = WeatherData::load(argv[2]);
        portableRequire(weather.rows() == header.rows &&
                        weather.cols() == header.cols &&
                        weather.firstTimestamp() <= start &&
                        weather.lastTimestamp() >= start + duration,
                        "Weather coverage mismatch");
        for (std::size_t i = 0; i < n; ++i) {
            portableRequire(weather.hasMapping(static_cast<std::uint32_t>(i)) ==
                (static_cast<CellState>(original[i]) != CellState::Excluded),
                "Weather-domain mapping mismatch");
        }
        portableRequire(initial > 0 &&
            initial + unburned + excluded + nonburnable == n &&
            weather.mappedCells() == n - excluded, "Initial state accounting mismatch");

        EnvironmentalRunner runner(
            header.rows, header.cols,
            header.pixel_width, header.pixel_height,
            static_cast<double>(dt),
            std::move(environment), parameters);

        const double setup_seconds = seconds(setup_start);
        std::cout << std::fixed << std::setprecision(6)
                  << "========== PORTABLE CONFIGURATION ==========\n"
                  << "Execution mode: " << (parallel ? "OPENMP" : "SEQUENTIAL") << "\n"
                  << "Configured team size: " << actual_threads << "\n"
                  << "Rows: " << header.rows << "\n"
                  << "Columns: " << header.cols << "\n"
                  << "Total cells: " << n << "\n"
                  << "Initial burning: " << initial << "\n"
                  << "Initial unburned: " << unburned << "\n"
                  << "Excluded: " << excluded << "\n"
                  << "Non-burnable: " << nonburnable << "\n"
                  << "Requested steps: " << steps << "\n"
                  << "Timestep seconds: " << dt << "\n"
                  << "[PASS] Complete weather-domain mapping" << std::endl;

        std::cout << "Scenario parameters: "
                  << (explicit_scenario ? "explicit" : "legacy defaults") << '\n';
        writeScenario(std::cout, parameters);
        if (explicit_weather) {
            std::cout << "Weather perturbation: explicit\n";
            writeWeatherPerturbation(std::cout, weather_parameters);
        }
        std::cout.flush();

        const auto simulation_start = Clock::now();
        double snapshot_seconds = 0.0, propagation_seconds = 0.0;
        std::uint64_t total_new = 0;
        std::size_t completed = 0;
        for (std::int64_t k = 1; k <= steps; ++k) {
            const auto snapshot_start = Clock::now();
            const auto snapshot = weather.snapshot(start + (k - 1) * dt);
            snapshot_seconds += seconds(snapshot_start);
            const auto propagation_start = Clock::now();
            const auto result = runner.step(*fire, [&](std::uint32_t target) {
                const auto sample = weather.sample(target, snapshot);
                return explicit_weather ? perturbation.apply(sample) : sample;
            }, parallel);
            propagation_seconds += seconds(propagation_start);
            portableRequire(result.timestep == static_cast<std::size_t>(k) &&
                result.elapsed_seconds == static_cast<double>(k) * static_cast<double>(dt) &&
                result.newly_ignited <= unburned - total_new,
                "Portable timestep accounting mismatch");
            completed = result.timestep;
            total_new += result.newly_ignited;
            if (k == 1 || k % 10 == 0 || k == steps) {
                std::cout << "Step: " << k << " | Newly ignited: "
                          << result.newly_ignited << " | Total reached: "
                          << initial + total_new << std::endl;
            }
        }
        const double simulation_seconds = seconds(simulation_start);

        const auto audit_start = Clock::now();
        // Both CPU execution modes retain results in the host FireState.
        std::uint64_t final_burning = 0, final_unburned = 0;
        for (std::size_t i = 0; i < n; ++i) {
            const auto before = static_cast<CellState>(original[i]);
            const auto state = fire->current().at(i / header.cols, i % header.cols);
            const auto arrival = fire->arrivalAt(i / header.cols, i % header.cols);
            if (before == CellState::Excluded) {
                portableRequire(state == before && arrival == FireState::Excluded,
                                "Excluded cell changed");
            } else if (before == CellState::NonBurnable) {
                portableRequire(state == before && arrival == FireState::NonBurnable,
                                "Non-burnable cell changed");
            } else if (before == CellState::Burning) {
                portableRequire(state == before && arrival == 0,
                                "Historical ignition changed");
            } else {
                portableRequire(
                    (state == CellState::Unburned && arrival == FireState::Unreached) ||
                    (state == CellState::Burning && arrival > 0 && arrival <= steps),
                    "Invalid final fire state or arrival");
            }
            final_burning += state == CellState::Burning;
            final_unburned += state == CellState::Unburned;
        }
        portableRequire(final_burning == initial + total_new &&
                        final_unburned == unburned - total_new,
                        "Final state accounting mismatch");
        const double audit_seconds = seconds(audit_start);
        double output_seconds = 0.0;
        if (argc == 7) {
            const auto output_start = Clock::now();
            std::vector<std::uint8_t> states(n);
            std::vector<ArrivalTime> arrivals(n);
            for (std::size_t i = 0; i < n; ++i) {
                states[i] = static_cast<std::uint8_t>(
                    fire->current().at(i / header.cols, i % header.cols));
                arrivals[i] = fire->arrivalAt(
                    i / header.cols, i % header.cols);
            }
            const std::string prefix = argv[6];
            writeArray(prefix + "_state.bin", states);
            writeArray(prefix + "_arrival.bin", arrivals);
            output_seconds = seconds(output_start);
        }

        std::cout << "[PASS] Geographical barriers preserved\n"
                  << "[PASS] Historical ignitions preserved\n"
                  << "[PASS] Persistent arrival validity\n"
                  << "[PASS] Global state accounting\n"
                  << "========== EXECUTION SUMMARY ==========\n"
                  << "Initial burning cells: " << initial << "\n"
                  << "Newly ignited cells: " << total_new << "\n"
                  << "Final burning cells: " << final_burning << "\n"
                  << "Final unburned cells: " << final_unburned << "\n"
                  << "Completed updates: " << completed << "\n"
                  << "Elapsed physical seconds: " << runner.elapsedSeconds() << "\n"
                  << "Setup seconds: " << setup_seconds << "\n"
                  << "Weather snapshot seconds: " << snapshot_seconds << "\n"
                  << "Propagation seconds: " << propagation_seconds << "\n"
                  << "Simulation loop seconds: " << simulation_seconds << "\n"
                  << "Final audit seconds: " << audit_seconds << "\n"
                  << "Output seconds: " << output_seconds << "\n"
                  << "Physical model calibration: EXPERIMENTAL\n"
                  << (parallel ? "OPENMP" : "SEQUENTIAL")
                  << " HISTORICAL ENVIRONMENTAL SIMULATION PASSED" << std::endl;
        return 0;
    } catch (const std::exception& e) {
        std::cerr << "ERROR: " << e.what() << "\n";
        return 1;
    }
}
