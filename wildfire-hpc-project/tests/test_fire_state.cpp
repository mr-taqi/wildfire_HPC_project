#include "FireState.hpp"

#include <cassert>
#include <iostream>
#include <stdexcept>
#include <type_traits>
#include <utility>

using wildfire::CellState;
using wildfire::FireState;
using wildfire::Grid;

static_assert(
    std::is_same_v<
        decltype(std::declval<FireState&>().current()),
        const Grid&
    >,
    "Current buffer must be read-only"
);

void test_initial_buffers() {
    FireState fire(5, 7);

    assert(fire.timestep() == 0);
    assert(fire.current().rows() == 5);
    assert(fire.current().cols() == 7);
    assert(fire.next().size() == 35);

    for (int row = 0; row < 5; ++row) {
        for (int col = 0; col < 7; ++col) {
            assert(
                fire.current().at(row, col) ==
                CellState::Unburned
            );

            assert(
                fire.next().at(row, col) ==
                CellState::Unburned
            );
        }
    }

    std::cout << "[PASS] Initial buffers\n";
}

void test_initialization() {
    FireState fire(5, 5);

    fire.initializeCell(2, 2, CellState::Burning);
    fire.initializeCell(0, 0, CellState::Excluded);
    fire.initializeCell(4, 4, CellState::NonBurnable);

    assert(fire.current().at(2, 2) == CellState::Burning);
    assert(fire.next().at(2, 2) == CellState::Burning);

    assert(fire.current().at(0, 0) == CellState::Excluded);
    assert(fire.next().at(0, 0) == CellState::Excluded);

    assert(fire.current().at(4, 4) == CellState::NonBurnable);
    assert(fire.next().at(4, 4) == CellState::NonBurnable);

    std::cout << "[PASS] Initialization of both buffers\n";
}

void test_buffer_independence() {
    FireState fire(5, 5);

    fire.initializeCell(2, 2, CellState::Burning);

    fire.setNext(2, 3, CellState::Burning);

    assert(
        fire.current().at(2, 3) ==
        CellState::Unburned
    );

    assert(
        fire.next().at(2, 3) ==
        CellState::Burning
    );

    std::cout << "[PASS] Buffer independence\n";
}

void test_advance() {
    FireState fire(5, 5);

    fire.initializeCell(2, 2, CellState::Burning);
    fire.setNext(2, 3, CellState::Burning);

    fire.advance();

    assert(fire.timestep() == 1);

    assert(
        fire.current().at(2, 3) ==
        CellState::Burning
    );

    assert(
        fire.next().at(2, 3) ==
        CellState::Unburned
    );

    std::cout << "[PASS] Buffer role switching\n";
}

void test_repeated_advances() {
    FireState fire(3, 3);

    for (int step = 0; step < 10; ++step) {
        const CellState state =
            step % 2 == 0
            ? CellState::Burning
            : CellState::Unburned;

        for (int row = 0; row < 3; ++row) {
            for (int col = 0; col < 3; ++col) {
                fire.setNext(row, col, state);
            }
        }

        fire.advance();

        assert(
            fire.timestep() ==
            static_cast<std::size_t>(step + 1)
        );

        for (int row = 0; row < 3; ++row) {
            for (int col = 0; col < 3; ++col) {
                assert(
                    fire.current().at(row, col) ==
                    state
                );
            }
        }
    }

    std::cout << "[PASS] Repeated timestep advancement\n";
}

void test_invalid_access() {
    FireState fire(5, 5);

    bool caught = false;

    try {
        fire.setNext(-1, 0, CellState::Burning);
    } catch (const std::out_of_range&) {
        caught = true;
    }

    assert(caught);

    std::cout << "[PASS] Invalid next-buffer access rejected\n";
}

void test_late_initialization() {
    FireState fire(5, 5);

    fire.advance();

    bool caught = false;

    try {
        fire.initializeCell(2, 2, CellState::Burning);
    } catch (const std::logic_error&) {
        caught = true;
    }

    assert(caught);

    std::cout << "[PASS] Late initialization rejected\n";
}

int main() {
    std::cout << "========== FIRE STATE TESTS ==========\n";

    test_initial_buffers();
    test_initialization();
    test_buffer_independence();
    test_advance();
    test_repeated_advances();
    test_invalid_access();
    test_late_initialization();

    std::cout << "\nALL FIRE STATE TESTS PASSED\n";

    return 0;
}
