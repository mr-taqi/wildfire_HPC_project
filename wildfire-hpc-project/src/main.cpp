#include "SequentialRunner.hpp"

#include <iostream>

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

    std::cout << "\nSIMULATION COMPLETED\n";

    return 0;
}
