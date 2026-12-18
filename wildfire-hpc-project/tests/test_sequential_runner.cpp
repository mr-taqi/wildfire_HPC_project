#include "SequentialRunner.hpp"

#include <cassert>
#include <iostream>

using wildfire::CellState;
using wildfire::FireState;
using wildfire::SequentialRunner;
using wildfire::SpreadModel;

void test_zero_steps() {
    FireState fire(5, 5);
    SequentialRunner runner;

    fire.initializeCell(2, 2, CellState::Burning);

    runner.run(fire, 0);

    assert(fire.timestep() == 0);
    assert(fire.current().at(2, 2) == CellState::Burning);
    assert(fire.current().at(2, 3) == CellState::Unburned);

    std::cout << "[PASS] Zero-step execution\n";
}

void test_requested_steps() {
    FireState fire(7, 7);
    SequentialRunner runner;

    fire.initializeCell(3, 3, CellState::Burning);

    runner.run(fire, 3);

    assert(fire.timestep() == 3);
    assert(fire.current().at(3, 0) == CellState::Burning);
    assert(fire.current().at(0, 0) == CellState::Unburned);

    std::cout << "[PASS] Requested timestep count\n";
}

void test_reference_equivalence() {
    FireState actual(5, 7);
    FireState expected(5, 7);

    actual.initializeCell(2, 2, CellState::Burning);
    expected.initializeCell(2, 2, CellState::Burning);

    actual.initializeCell(2, 3, CellState::NonBurnable);
    expected.initializeCell(2, 3, CellState::NonBurnable);

    SequentialRunner runner;
    SpreadModel model;

    runner.run(actual, 4);

    for (int step = 0; step < 4; ++step) {
        model.step(expected);
    }

    assert(actual.timestep() == expected.timestep());

    for (int row = 0; row < 5; ++row) {
        for (int col = 0; col < 7; ++col) {
            assert(
                actual.current().at(row, col) ==
                expected.current().at(row, col)
            );
        }
    }

    std::cout << "[PASS] Reference execution equivalence\n";
}

void test_repeated_runs() {
    FireState fire(7, 7);
    SequentialRunner runner;

    fire.initializeCell(3, 3, CellState::Burning);

    runner.run(fire, 2);
    runner.run(fire, 3);

    assert(fire.timestep() == 5);

    std::cout << "[PASS] Repeated runner execution\n";
}

int main() {
    std::cout << "========== RUNNER TESTS ==========\n";

    test_zero_steps();
    test_requested_steps();
    test_reference_equivalence();
    test_repeated_runs();

    std::cout << "\nALL RUNNER TESTS PASSED\n";

    return 0;
}
