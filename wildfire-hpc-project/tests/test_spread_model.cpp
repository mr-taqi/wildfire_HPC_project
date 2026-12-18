#include "SpreadModel.hpp"

#include <cassert>
#include <iostream>

using wildfire::CellState;
using wildfire::FireState;
using wildfire::Grid;
using wildfire::SpreadModel;

std::size_t countBurning(const Grid& grid) {
    std::size_t count = 0;

    for (std::size_t row = 0;
         row < grid.rows(); ++row) {

        for (std::size_t col = 0;
             col < grid.cols(); ++col) {

            if (grid.at(row, col) ==
                CellState::Burning) {
                ++count;
            }
        }
    }

    return count;
}

void test_no_ignition() {
    FireState fire(5, 5);
    SpreadModel model;

    model.step(fire);

    assert(countBurning(fire.current()) == 0);
    assert(fire.timestep() == 1);

    std::cout << "[PASS] No spontaneous ignition\n";
}

void test_centre_ignition() {
    FireState fire(5, 5);
    SpreadModel model;

    fire.initializeCell(2, 2, CellState::Burning);

    model.step(fire);

    assert(countBurning(fire.current()) == 5);

    for (int row = 0; row < 5; ++row) {
        for (int col = 0; col < 5; ++col) {
            const bool expected =
                (row == 2 && col >= 1 && col <= 3) ||
                (col == 2 && row >= 1 && row <= 3);

            assert(
                fire.current().at(row, col) ==
                (expected ? CellState::Burning
                          : CellState::Unburned)
            );
        }
    }

    std::cout << "[PASS] Four-neighbour propagation\n";
}

void test_no_cascading() {
    FireState fire(1, 5);
    SpreadModel model;

    fire.initializeCell(0, 0, CellState::Burning);

    model.step(fire);

    assert(countBurning(fire.current()) == 2);

    assert(
        fire.current().at(0, 2) ==
        CellState::Unburned
    );

    model.step(fire);

    assert(countBurning(fire.current()) == 3);

    std::cout << "[PASS] No within-timestep cascading\n";
}

void test_corner_ignition() {
    FireState fire(5, 7);
    SpreadModel model;

    fire.initializeCell(0, 0, CellState::Burning);

    model.step(fire);

    assert(countBurning(fire.current()) == 3);
    assert(fire.current().at(0, 1) == CellState::Burning);
    assert(fire.current().at(1, 0) == CellState::Burning);
    assert(fire.current().at(1, 1) == CellState::Unburned);
    assert(fire.current().at(0, 6) == CellState::Unburned);
    assert(fire.current().at(4, 0) == CellState::Unburned);

    std::cout << "[PASS] Corner and boundary handling\n";
}

void test_nonburnable_barrier() {
    FireState fire(1, 5);
    SpreadModel model;

    fire.initializeCell(0, 0, CellState::Burning);
    fire.initializeCell(0, 2, CellState::NonBurnable);

    for (int step = 0; step < 5; ++step) {
        model.step(fire);
    }

    assert(countBurning(fire.current()) == 2);
    assert(fire.current().at(0, 2) == CellState::NonBurnable);
    assert(fire.current().at(0, 3) == CellState::Unburned);
    assert(fire.current().at(0, 4) == CellState::Unburned);

    std::cout << "[PASS] Non-burnable barrier preserved\n";
}

void test_excluded_cell() {
    FireState fire(1, 5);
    SpreadModel model;

    fire.initializeCell(0, 0, CellState::Burning);
    fire.initializeCell(0, 2, CellState::Excluded);

    for (int step = 0; step < 5; ++step) {
        model.step(fire);
    }

    assert(countBurning(fire.current()) == 2);
    assert(fire.current().at(0, 2) == CellState::Excluded);
    assert(fire.current().at(0, 3) == CellState::Unburned);

    std::cout << "[PASS] Excluded cell preserved\n";
}

void test_burned_cell() {
    FireState fire(1, 3);
    SpreadModel model;

    fire.initializeCell(0, 0, CellState::Burning);
    fire.initializeCell(0, 1, CellState::Burned);

    model.step(fire);

    assert(fire.current().at(0, 1) == CellState::Burned);
    assert(fire.current().at(0, 2) == CellState::Unburned);

    std::cout << "[PASS] Burned cell does not reignite\n";
}

void test_multiple_timesteps() {
    FireState fire(7, 7);
    SpreadModel model;

    fire.initializeCell(3, 3, CellState::Burning);

    const std::size_t expected[] = {
        1, 5, 13, 25, 37, 45, 49
    };

    for (int step = 0; step <= 6; ++step) {
        assert(
            countBurning(fire.current()) ==
            expected[step]
        );

        assert(
            fire.timestep() ==
            static_cast<std::size_t>(step)
        );

        if (step < 6) {
            model.step(fire);
        }
    }

    std::cout << "[PASS] Multi-timestep propagation\n";
}

int main() {
    std::cout << "========== SPREAD MODEL TESTS ==========\n";

    test_no_ignition();
    test_centre_ignition();
    test_no_cascading();
    test_corner_ignition();
    test_nonburnable_barrier();
    test_excluded_cell();
    test_burned_cell();
    test_multiple_timesteps();

    std::cout << "\nALL SPREAD MODEL TESTS PASSED\n";

    return 0;
}
