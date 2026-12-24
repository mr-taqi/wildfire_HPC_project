#include "SequentialRunner.hpp"

#include <cassert>
#include <iostream>

using wildfire::CellState;
using wildfire::FireState;
using wildfire::Grid;
using wildfire::SpreadModel;
using wildfire::SequentialRunner;

void assertEqual(
    const Grid& first,
    const Grid& second
) {
    assert(first.rows() == second.rows());
    assert(first.cols() == second.cols());

    for (std::size_t row = 0;
         row < first.rows(); ++row) {

        for (std::size_t col = 0;
             col < first.cols(); ++col) {

            assert(
                first.at(row, col) ==
                second.at(row, col)
            );
        }
    }
}

void reverseStep(FireState& fire) {
    const Grid& current = fire.current();

    const auto rows =
        static_cast<std::ptrdiff_t>(
            current.rows()
        );

    const auto cols =
        static_cast<std::ptrdiff_t>(
            current.cols()
        );

    for (auto row = rows; row > 0;) {
        --row;

        for (auto col = cols; col > 0;) {
            --col;

            CellState state =
                current.at(row, col);

            if (state == CellState::Unburned) {
                const auto burning =
                    [&](std::ptrdiff_t r,
                        std::ptrdiff_t c) {

                        return current.inBounds(r, c)
                            && current.at(r, c)
                                == CellState::Burning;
                    };

                if (burning(row - 1, col) ||
                    burning(row + 1, col) ||
                    burning(row, col - 1) ||
                    burning(row, col + 1)) {

                    state = CellState::Burning;
                }
            }

            fire.setNext(row, col, state);
        }
    }

    fire.advance();
}

void test_traversal_independence() {
    FireState forward(9, 11);
    FireState reverse(9, 11);

    for (FireState* fire : {&forward, &reverse}) {
        fire->initializeCell(
            2, 3, CellState::Burning
        );

        fire->initializeCell(
            7, 8, CellState::Burning
        );

        fire->initializeCell(
            3, 3, CellState::NonBurnable
        );

        fire->initializeCell(
            4, 4, CellState::Excluded
        );

        fire->initializeCell(
            5, 5, CellState::Burned
        );
    }

    SpreadModel model;

    for (int step = 0; step < 12; ++step) {
        model.step(forward);
        reverseStep(reverse);

        assert(
            forward.timestep() ==
            reverse.timestep()
        );

        assertEqual(
            forward.current(),
            reverse.current()
        );

        for (std::size_t row = 0;
             row < forward.current().rows(); ++row) {

            for (std::size_t col = 0;
                 col < forward.current().cols(); ++col) {

                assert(
                    forward.arrivalAt(row, col) ==
                    reverse.arrivalAt(row, col)
                );
            }
        }
    }

    std::cout
        << "[PASS] State and arrival traversal-order independence\n";
}

void test_multiple_ignitions() {
    FireState fire(1, 7);
    SpreadModel model;

    fire.initializeCell(
        0, 0, CellState::Burning
    );

    fire.initializeCell(
        0, 6, CellState::Burning
    );

    model.step(fire);

    const CellState expected[] = {
        CellState::Burning,
        CellState::Burning,
        CellState::Unburned,
        CellState::Unburned,
        CellState::Unburned,
        CellState::Burning,
        CellState::Burning
    };

    for (int col = 0; col < 7; ++col) {
        assert(
            fire.current().at(0, col) ==
            expected[col]
        );
    }

    model.step(fire);

    assert(
        fire.current().at(0, 3) ==
        CellState::Unburned
    );

    model.step(fire);

    for (int col = 0; col < 7; ++col) {
        assert(
            fire.current().at(0, col) ==
            CellState::Burning
        );
    }

    std::cout
        << "[PASS] Multiple ignition sources\n";
}

void test_single_cell() {
    const CellState states[] = {
        CellState::Unburned,
        CellState::Burning,
        CellState::Burned,
        CellState::NonBurnable,
        CellState::Excluded
    };

    SpreadModel model;

    for (const CellState state : states) {
        FireState fire(1, 1, state);

        model.step(fire);

        assert(fire.timestep() == 1);
        assert(fire.current().at(0, 0) == state);
    }

    std::cout
        << "[PASS] Single-cell grid handling\n";
}

void test_complete_experiment() {
    FireState fire(9, 9);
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

    // Expected shortest-path arrival timesteps.
    // -1 = excluded; -2 = non-burnable.

    const int arrival[9][9] = {
        {-1, 5, 4, 5, 6, 7, 8, 9,-1},
        { 5, 4, 3, 4, 5, 6, 7, 8, 9},
        { 4, 3, 2, 3,-2, 7, 8, 9,10},
        { 3, 2, 1, 2,-2, 8, 9,10,11},
        { 2, 1, 0, 1,-2, 9,10,11,12},
        { 3, 2, 1, 2,-2, 8, 9,10,11},
        { 4, 3, 2, 3,-2, 7, 8, 9,10},
        { 5, 4, 3, 4, 5, 6, 7, 8, 9},
        {-1, 5, 4, 5, 6, 7, 8, 9,-1}
    };

    for (int step = 0; step <= 12; ++step) {
        assert(
            fire.timestep() ==
            static_cast<std::size_t>(step)
        );

        for (int row = 0; row < 9; ++row) {
            for (int col = 0; col < 9; ++col) {
                const int value = arrival[row][col];

                CellState expected =
                    CellState::Unburned;

                if (value == -1) {
                    expected = CellState::Excluded;
                } else if (value == -2) {
                    expected = CellState::NonBurnable;
                } else if (value <= step) {
                    expected = CellState::Burning;
                }

                assert(
                    fire.current().at(row, col) ==
                    expected
                );

                const wildfire::ArrivalTime expected_arrival =
                    value == -1
                    ? FireState::Excluded
                    : value == -2
                    ? FireState::NonBurnable
                    : value <= step
                    ? value
                    : FireState::Unreached;

                assert(
                    fire.arrivalAt(row, col) ==
                    expected_arrival
                );
            }
        }

        if (step < 12) {
            runner.run(fire, 1);
        }
    }

    std::cout
        << "[PASS] Complete experiment state and arrival validation\n";
}

int main() {
    std::cout
        << "========== EXTENDED CORRECTNESS TESTS ==========\n";

    test_traversal_independence();
    test_multiple_ignitions();
    test_single_cell();
    test_complete_experiment();

    std::cout
        << "\nALL EXTENDED CORRECTNESS TESTS PASSED\n";

    return 0;
}
