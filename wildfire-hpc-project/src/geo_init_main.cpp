#include "GeoInitialization.hpp"
#include "GeoRaster.hpp"

#include <array>
#include <cstddef>
#include <iomanip>
#include <iostream>
#include <stdexcept>

int main(int argc, char* argv[]) {
    using wildfire::CellState;
    using wildfire::FireState;
    using wildfire::ArrivalTime;

    if (argc != 3) {
        std::cerr
            << "Usage: wildfire_geo_init "
            << "<fuel_raster> <domain_mask>\n";

        return 1;
    }

    try {
        std::cout
            << "========== GEOGRAPHICAL INITIALIZATION ==========\n";

        std::cout
            << "\nLoading fuel raster:\n"
            << argv[1] << '\n';

        const auto fuel =
            wildfire::readByteRaster(argv[1]);

        std::cout
            << "\nLoading domain mask:\n"
            << argv[2] << '\n';

        const auto domain =
            wildfire::readByteRaster(argv[2]);

        wildfire::validateRasterAlignment(
            fuel.metadata,
            domain.metadata
        );

        std::cout << "\nRaster alignment: PASSED\n";

        const auto fire =
            wildfire::initializeGeographicalFireState(
                fuel,
                domain
            );

        const auto rows = fire.current().rows();
        const auto cols = fire.current().cols();

        std::size_t unburned = 0;
        std::size_t burning = 0;
        std::size_t burned = 0;
        std::size_t nonburnable = 0;
        std::size_t excluded = 0;

        std::size_t state_mismatches = 0;
        std::size_t buffer_mismatches = 0;
        std::size_t arrival_mismatches = 0;

        std::array<std::size_t, 11> fuel_counts{};

        std::size_t index = 0;

        for (std::size_t row = 0; row < rows; ++row) {
            for (std::size_t col = 0; col < cols;
                 ++col, ++index) {

                const auto r =
                    static_cast<std::ptrdiff_t>(row);

                const auto c =
                    static_cast<std::ptrdiff_t>(col);

                const auto state =
                    fire.current().at(r, c);

                const auto next_state =
                    fire.next().at(r, c);

                const auto arrival =
                    fire.arrivalAt(r, c);

                const auto code =
                    fuel.values[index];

                const auto mask =
                    domain.values[index];

                CellState expected_state;
                ArrivalTime expected_arrival;

                if (mask == 0) {
                    expected_state =
                        CellState::Excluded;

                    expected_arrival =
                        FireState::Excluded;

                } else if (
                    code == 6 || code == 7
                ) {
                    expected_state =
                        CellState::NonBurnable;

                    expected_arrival =
                        FireState::NonBurnable;

                } else {
                    expected_state =
                        CellState::Unburned;

                    expected_arrival =
                        FireState::Unreached;
                }

                if (state != expected_state) {
                    ++state_mismatches;
                }

                if (next_state != expected_state) {
                    ++buffer_mismatches;
                }

                if (arrival != expected_arrival) {
                    ++arrival_mismatches;
                }

                if (mask == 1) {
                    ++fuel_counts.at(code);
                }

                switch (state) {
                    case CellState::Unburned:
                        ++unburned;
                        break;

                    case CellState::Burning:
                        ++burning;
                        break;

                    case CellState::Burned:
                        ++burned;
                        break;

                    case CellState::NonBurnable:
                        ++nonburnable;
                        break;

                    case CellState::Excluded:
                        ++excluded;
                        break;

                    default:
                        throw std::runtime_error(
                            "Unknown simulation state"
                        );
                }
            }
        }

        const auto total =
            unburned + burning + burned +
            nonburnable + excluded;

        const auto valid_domain =
            total - excluded;

        std::cout
            << "\n========== GRID SUMMARY ==========\n";

        std::cout << "Rows: " << rows << '\n';
        std::cout << "Columns: " << cols << '\n';
        std::cout << "Total cells: " << total << '\n';

        std::cout
            << "Initial timestep: "
            << fire.timestep() << '\n';

        std::cout
            << "\n========== CELL STATE SUMMARY ==========\n";

        std::cout << "Unburned: " << unburned << '\n';
        std::cout << "Burning: " << burning << '\n';
        std::cout << "Burned: " << burned << '\n';

        std::cout
            << "NonBurnable: " << nonburnable << '\n';

        std::cout
            << "Excluded: " << excluded << '\n';

        std::cout
            << "Valid domain: " << valid_domain << '\n';

        std::cout
            << std::fixed << std::setprecision(4)
            << "Domain coverage: "
            << 100.0 * static_cast<double>(valid_domain)
                / static_cast<double>(total)
            << "%\n";

        std::cout
            << "\n========== FUEL CLASS DISTRIBUTION ==========\n";

        for (std::size_t code = 1;
             code < fuel_counts.size(); ++code) {

            std::cout
                << "Fuel code " << code << ": "
                << fuel_counts[code] << '\n';
        }

        std::cout
            << "\n========== CELL-LEVEL VALIDATION ==========\n";

        std::cout
            << "Current state comparisons: "
            << total << '\n';

        std::cout
            << "Next state comparisons: "
            << total << '\n';

        std::cout
            << "Arrival record comparisons: "
            << total << '\n';

        std::cout
            << "Current state mismatches: "
            << state_mismatches << '\n';

        std::cout
            << "Next state mismatches: "
            << buffer_mismatches << '\n';

        std::cout
            << "Arrival record mismatches: "
            << arrival_mismatches << '\n';

        if (total != rows * cols ||
            fire.timestep() != 0 ||
            state_mismatches != 0 ||
            buffer_mismatches != 0 ||
            arrival_mismatches != 0 ||
            burning != 0 ||
            burned != 0) {

            throw std::runtime_error(
                "Geographical initialization validation failed"
            );
        }

        std::cout
            << "\nGEOGRAPHICAL INITIALIZATION PASSED\n";

        return 0;

    } catch (const std::exception& error) {
        std::cerr
            << "\nERROR: " << error.what() << '\n';

        return 1;
    }
}
