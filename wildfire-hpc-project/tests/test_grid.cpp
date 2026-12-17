#include "Grid.hpp"

#include <cassert>
#include <iostream>
#include <stdexcept>

using wildfire::CellState;
using wildfire::Grid;

void test_dimensions() {
    Grid grid(5, 7);

    assert(grid.rows() == 5);
    assert(grid.cols() == 7);
    assert(grid.size() == 35);

    std::cout << "[PASS] Grid dimensions\n";
}

void test_initial_state() {
    Grid grid(5, 5);

    for (int row = 0; row < 5; ++row) {
        for (int col = 0; col < 5; ++col) {
            assert(
                grid.at(row, col) ==
                CellState::Unburned
            );
        }
    }

    std::cout << "[PASS] Initial cell states\n";
}

void test_indexing() {
    Grid grid(5, 7);

    assert(grid.index(0, 0) == 0);
    assert(grid.index(0, 6) == 6);
    assert(grid.index(1, 0) == 7);
    assert(grid.index(2, 3) == 17);
    assert(grid.index(4, 6) == 34);

    std::cout << "[PASS] Row-major indexing\n";
}

void test_boundaries() {
    Grid grid(5, 7);

    assert(grid.inBounds(0, 0));
    assert(grid.inBounds(4, 6));

    assert(!grid.inBounds(-1, 0));
    assert(!grid.inBounds(0, -1));
    assert(!grid.inBounds(5, 0));
    assert(!grid.inBounds(0, 7));

    std::cout << "[PASS] Boundary checking\n";
}

void test_state_modification() {
    Grid grid(5, 5);

    grid.at(2, 2) = CellState::Burning;
    grid.at(0, 0) = CellState::Excluded;
    grid.at(4, 4) = CellState::NonBurnable;

    assert(grid.at(2, 2) == CellState::Burning);
    assert(grid.at(0, 0) == CellState::Excluded);
    assert(grid.at(4, 4) == CellState::NonBurnable);
    assert(grid.at(2, 3) == CellState::Unburned);

    const Grid& readonly = grid;

    assert(
        readonly.at(2, 2) == CellState::Burning
    );

    std::cout << "[PASS] Cell state modification\n";
}

void test_invalid_access() {
    Grid grid(5, 5);

    bool caught = false;

    try {
        grid.at(-1, 0);
    } catch (const std::out_of_range&) {
        caught = true;
    }

    assert(caught);

    std::cout << "[PASS] Invalid access rejected\n";
}

void test_invalid_dimensions() {
    bool caught = false;

    try {
        Grid grid(0, 5);
    } catch (const std::invalid_argument&) {
        caught = true;
    }

    assert(caught);

    std::cout << "[PASS] Invalid dimensions rejected\n";
}

int main() {
    std::cout << "========== GRID TESTS ==========\n";

    test_dimensions();
    test_initial_state();
    test_indexing();
    test_boundaries();
    test_state_modification();
    test_invalid_access();
    test_invalid_dimensions();

    std::cout << "\nALL GRID TESTS PASSED\n";

    return 0;
}
