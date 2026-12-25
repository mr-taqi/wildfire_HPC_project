#include "GeoInitialization.hpp"
#include "GeoOutput.hpp"
#include "GeoRaster.hpp"
#include "HistoricalIgnition.hpp"
#include "SequentialRunner.hpp"

#include <array>
#include <charconv>
#include <chrono>
#include <cstddef>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

namespace {

using namespace wildfire;

struct StateCounts {
    std::size_t unburned = 0;
    std::size_t burning = 0;
    std::size_t burned = 0;
    std::size_t nonburnable = 0;
    std::size_t excluded = 0;
};

void require(
    bool condition,
    const std::string& message
) {
    if (!condition) {
        throw std::runtime_error(message);
    }
}

std::size_t parseSteps(const std::string& text) {

    std::size_t steps = 0;

    const auto result = std::from_chars(
        text.data(),
        text.data() + text.size(),
        steps
    );

    require(
        result.ec == std::errc{} &&
        result.ptr == text.data() + text.size(),
        "Invalid timestep count"
    );

    require(
        steps <= static_cast<std::size_t>(
            std::numeric_limits<ArrivalTime>::max()
        ),
        "Timestep exceeds arrival-time range"
    );

    return steps;
}

StateCounts summarize(const FireState& fire) {

    StateCounts counts;

    const auto& grid = fire.current();

    for (std::size_t row = 0;
         row < grid.rows(); ++row) {

        for (std::size_t col = 0;
             col < grid.cols(); ++col) {

            const auto state = grid.at(
                static_cast<std::ptrdiff_t>(row),
                static_cast<std::ptrdiff_t>(col)
            );

            switch (state) {

                case CellState::Unburned:
                    ++counts.unburned;
                    break;

                case CellState::Burning:
                    ++counts.burning;
                    break;

                case CellState::Burned:
                    ++counts.burned;
                    break;

                case CellState::NonBurnable:
                    ++counts.nonburnable;
                    break;

                case CellState::Excluded:
                    ++counts.excluded;
                    break;
            }
        }
    }

    return counts;
}

void printSummary(
    const FireState& fire,
    const StateCounts& counts
) {

    std::cout
        << "Step: " << fire.timestep()
        << " | Unburned: " << counts.unburned
        << " | Burning: " << counts.burning
        << " | Burned: " << counts.burned
        << " | NonBurnable: " << counts.nonburnable
        << " | Excluded: " << counts.excluded
        << '\n';
}

std::vector<ArrivalTime> referenceArrival(
    const ByteRaster& fuel,
    const ByteRaster& domain,
    const std::vector<IgnitionCell>& sources,
    std::size_t steps
) {

    const auto rows = fuel.metadata.rows;
    const auto cols = fuel.metadata.cols;

    std::vector<ArrivalTime> arrival(
        rows * cols,
        FireState::Unreached
    );

    // Build reference barriers directly from raster values.
    for (std::size_t i = 0; i < arrival.size(); ++i) {

        if (domain.values[i] == 0) {

            arrival[i] = FireState::Excluded;

        } else if (
            fuel.values[i] == 6 ||
            fuel.values[i] == 7
        ) {

            arrival[i] = FireState::NonBurnable;
        }
    }

    std::vector<std::size_t> queue;

    for (const auto& source : sources) {

        const auto index =
            static_cast<std::size_t>(source.row)
            * cols
            + static_cast<std::size_t>(source.col);

        require(
            arrival.at(index) == FireState::Unreached,
            "Invalid BFS source"
        );

        arrival[index] = 0;

        queue.push_back(index);
    }

    const std::array<
        std::pair<std::ptrdiff_t, std::ptrdiff_t>, 4
    > directions{{
        {-1, 0},
        {1, 0},
        {0, -1},
        {0, 1}
    }};

    for (std::size_t head = 0;
         head < queue.size(); ++head) {

        const auto index = queue[head];

        const auto distance = arrival[index];

        if (static_cast<std::size_t>(distance) >= steps) {
            continue;
        }

        const auto row =
            static_cast<std::ptrdiff_t>(index / cols);

        const auto col =
            static_cast<std::ptrdiff_t>(index % cols);

        for (const auto& direction : directions) {

            const auto r = row + direction.first;
            const auto c = col + direction.second;

            if (r < 0 || c < 0 ||
                static_cast<std::size_t>(r) >= rows ||
                static_cast<std::size_t>(c) >= cols) {

                continue;
            }

            const auto next_index =
                static_cast<std::size_t>(r) * cols
                + static_cast<std::size_t>(c);

            if (arrival[next_index]
                    != FireState::Unreached) {

                continue;
            }

            arrival[next_index] = distance + 1;

            queue.push_back(next_index);
        }
    }

    return arrival;
}

void validateAgainstReference(
    const FireState& fire,
    const std::vector<ArrivalTime>& reference,
    bool check_next_buffer
) {

    const auto& grid = fire.current();

    require(
        reference.size() == grid.size(),
        "Reference grid size mismatch"
    );

    std::size_t arrival_mismatches = 0;
    std::size_t state_mismatches = 0;
    std::size_t buffer_mismatches = 0;

    std::size_t index = 0;

    for (std::size_t row = 0;
         row < grid.rows(); ++row) {

        for (std::size_t col = 0;
             col < grid.cols(); ++col, ++index) {

            const auto r =
                static_cast<std::ptrdiff_t>(row);

            const auto c =
                static_cast<std::ptrdiff_t>(col);

            const auto expected = reference[index];

            if (fire.arrivalAt(r, c) != expected) {
                ++arrival_mismatches;
            }

            CellState expected_state;

            if (expected == FireState::Excluded) {

                expected_state = CellState::Excluded;

            } else if (
                expected == FireState::NonBurnable
            ) {

                expected_state = CellState::NonBurnable;

            } else if (
                expected == FireState::Unreached
            ) {

                expected_state = CellState::Unburned;

            } else {

                // Every reached cell remains Burning
                // in the persistent-burning baseline.
                require(
                    expected >= 0 &&
                    static_cast<std::size_t>(expected)
                        <= fire.timestep(),
                    "Invalid reference arrival timestep"
                );

                expected_state = CellState::Burning;
            }

            if (grid.at(r, c) != expected_state) {
                ++state_mismatches;
            }

            if (check_next_buffer &&
                fire.next().at(r, c) != expected_state) {

                ++buffer_mismatches;
            }
        }
    }

    std::cout
        << "Arrival comparisons: " << grid.size() << '\n'
        << "State comparisons: " << grid.size() << '\n'
        << "Arrival mismatches: "
        << arrival_mismatches << '\n'
        << "State mismatches: "
        << state_mismatches << '\n';

    if (check_next_buffer) {

        std::cout
            << "Next-buffer comparisons: "
            << grid.size() << '\n'
            << "Next-buffer mismatches: "
            << buffer_mismatches << '\n';
    }

    require(
        arrival_mismatches == 0 &&
        state_mismatches == 0 &&
        buffer_mismatches == 0,
        "Independent reference validation failed"
    );

    std::cout << "Independent reference: PASS\n";
}

} // namespace

int main(int argc, char* argv[]) {

    using namespace wildfire;

    if (argc != 5 && argc != 6) {

        std::cerr
            << "Usage: wildfire_historical_sim "
            << "<fuel_raster> <domain_mask> "
            << "<ignitions_csv> <steps> [output_directory]\n";

        return 1;
    }

    try {

        const auto steps = parseSteps(argv[4]);

        const auto fuel = readByteRaster(argv[1]);

        const auto domain = readByteRaster(argv[2]);

        auto fire = initializeGeographicalFireState(
            fuel, domain
        );

        const auto ignitions =
            loadHistoricalIgnitions(argv[3]);

        std::cout
            << "========== HISTORICAL INITIALIZATION ==========\n"
            << "Rows: " << fire.current().rows() << '\n'
            << "Columns: " << fire.current().cols() << '\n'
            << "Total cells: " << fire.current().size() << '\n'
            << "Loaded ignition cells: "
            << ignitions.size() << '\n';

        initializeHistoricalIgnitions(
            fire, ignitions
        );

        const auto initial = summarize(fire);

        require(
            initial.burning == ignitions.size() &&
            initial.burned == 0 &&
            fire.timestep() == 0,
            "Incorrect initial burning state"
        );

        printSummary(fire, initial);

        validateAgainstReference(
            fire,
            referenceArrival(
                fuel, domain, ignitions, 0
            ),
            true
        );

        std::cout
            << "\n========== SEQUENTIAL PROPAGATION ==========\n"
            << "Requested timesteps: " << steps << '\n';

        const auto start =
            std::chrono::steady_clock::now();

        SequentialRunner runner;

        runner.run(fire, steps);

        const auto end =
            std::chrono::steady_clock::now();

        const std::chrono::duration<double> elapsed =
            end - start;

        const auto final = summarize(fire);

        printSummary(fire, final);

        require(
            fire.timestep() == steps,
            "Unexpected final timestep"
        );

        require(
            initial.excluded == final.excluded &&
            initial.nonburnable == final.nonburnable,
            "Barrier population changed"
        );

        require(
            final.unburned + final.burning +
            final.burned + final.nonburnable +
            final.excluded == fire.current().size(),
            "State accounting mismatch"
        );

        std::cout
            << "\n========== INDEPENDENT BFS VALIDATION ==========\n";

        const auto reference = referenceArrival(
            fuel, domain, ignitions, steps
        );

        validateAgainstReference(
            fire, reference, false
        );

        if (argc == 6) {
            std::cout
                << "\n========== GEO OUTPUT ==========\n";

            writeSimulationOutputs(
                fire,
                fuel.metadata,
                argv[5]
            );
        }

        std::cout
            << "\n========== EXECUTION SUMMARY ==========\n"
            << "Initial burning cells: "
            << initial.burning << '\n'
            << "Final burning cells: "
            << final.burning << '\n'
            << "Final burned cells: "
            << final.burned << '\n'
            << "Total reached cells: "
            << final.burning + final.burned << '\n'
            << "Propagation runtime (seconds): "
            << elapsed.count() << '\n'
            << "Physical timestep duration: UNCALIBRATED\n"
            << "\nHISTORICAL SIMULATION PASSED\n";

        return 0;

    } catch (const std::exception& error) {

        std::cerr
            << "ERROR: " << error.what() << '\n';

        return 1;
    }
}
