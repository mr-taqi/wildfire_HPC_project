#include "SequentialRunner.hpp"

#include <iostream>
#include <iomanip>

using wildfire::CellState;
using wildfire::FireState;
using wildfire::Grid;
using wildfire::SequentialRunner;

char stateSymbol(CellState state) {
    switch (state) {
        case CellState::Unburned:
            return '.';

        case CellState::Burning:
            return 'F';

        case CellState::Burned:
            return 'B';

        case CellState::NonBurnable:
            return '#';

        case CellState::Excluded:
            return 'X';
    }

    return '?';
}

void printGrid(const FireState& fire) {
    const Grid& grid = fire.current();

    std::size_t burning = 0;
    std::size_t unburned = 0;

    std::cout << "\n========== TIMESTEP "
              << fire.timestep()
              << " ==========\n";

    for (std::size_t row = 0;
         row < grid.rows(); ++row) {

        for (std::size_t col = 0;
             col < grid.cols(); ++col) {

            const CellState state =
                grid.at(row, col);

            std::cout << stateSymbol(state)
                      << ' ';

            if (state == CellState::Burning) {
                ++burning;
            }

            if (state == CellState::Unburned) {
                ++unburned;
            }
        }

        std::cout << '\n';
    }

    std::cout << "Burning cells: "
              << burning << '\n';

    std::cout << "Unburned cells: "
              << unburned << '\n';
}


void printArrivalTimes(const FireState& fire) {
    const Grid& grid = fire.current();

    std::size_t reached = 0;
    std::size_t unreached = 0;
    std::size_t nonburnable = 0;
    std::size_t excluded = 0;
    std::size_t unknown = 0;

    wildfire::ArrivalTime latest = 0;

    std::cout << "\n========== ARRIVAL TIME MATRIX ==========\n";

    std::cout
        << "Values represent first ignition timesteps.\n"
        << "X = Excluded\n"
        << "# = Non-burnable\n"
        << "U = Unreached\n"
        << "? = Unknown prior ignition\n\n";

    for (std::size_t row = 0; row < grid.rows(); ++row) {

        for (std::size_t col = 0; col < grid.cols(); ++col) {

            const auto arrival = fire.arrivalAt(row, col);

            std::cout << std::setw(4);

            if (arrival == FireState::Excluded) {
                std::cout << 'X';
                ++excluded;

            } else if (arrival == FireState::NonBurnable) {
                std::cout << '#';
                ++nonburnable;

            } else if (arrival == FireState::Unreached) {
                std::cout << 'U';
                ++unreached;

            } else if (arrival == FireState::UnknownArrival) {
                std::cout << '?';
                ++unknown;

            } else {
                std::cout << arrival;
                ++reached;

                if (arrival > latest) {
                    latest = arrival;
                }
            }
        }

        std::cout << '\n';
    }

    std::cout << "\n========== ARRIVAL SUMMARY ==========\n";

    std::cout << "Reached cells: " << reached << '\n';
    std::cout << "Unreached cells: " << unreached << '\n';
    std::cout << "Non-burnable cells: " << nonburnable << '\n';
    std::cout << "Excluded cells: " << excluded << '\n';
    std::cout << "Unknown prior arrivals: " << unknown << '\n';

    if (reached > 0) {
        std::cout << "Latest arrival timestep: "
                  << latest << '\n';
    } else {
        std::cout << "Latest arrival timestep: N/A\n";
    }

    std::cout << "Total classified cells: "
              << reached + unreached + nonburnable
                 + excluded + unknown
              << '\n';
}

int main() {
    constexpr std::size_t rows = 9;
    constexpr std::size_t cols = 9;
    constexpr std::size_t steps = 12;

    FireState fire(rows, cols);
    SequentialRunner runner;

    fire.initializeCell(
        4, 2, CellState::Burning
    );

    for (int row = 2; row <= 6; ++row) {
        fire.initializeCell(
            row, 4, CellState::NonBurnable
        );
    }

    fire.initializeCell(0, 0, CellState::Excluded);
    fire.initializeCell(0, 8, CellState::Excluded);
    fire.initializeCell(8, 0, CellState::Excluded);
    fire.initializeCell(8, 8, CellState::Excluded);

    std::cout
        << "WILDFIRE HPC SIMULATION\n"
        << "Sequential deterministic baseline\n"
        << "Grid: " << rows << " x " << cols << '\n'
        << "Simulation steps: " << steps << '\n'
        << "\nLegend:\n"
        << ". = Unburned\n"
        << "F = Burning\n"
        << "B = Burned\n"
        << "# = Non-burnable\n"
        << "X = Excluded\n";

    printGrid(fire);

    for (std::size_t step = 0;
         step < steps; ++step) {

        runner.run(fire, 1);

        printGrid(fire);
    }

    printArrivalTimes(fire);

    std::cout << "\nSIMULATION COMPLETED\n";

    return 0;
}
