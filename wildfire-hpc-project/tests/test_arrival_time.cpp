#include "FireState.hpp"
#include "SpreadModel.hpp"

#include <cassert>
#include <iostream>
#include <stdexcept>

using wildfire::CellState;
using wildfire::FireState;
using wildfire::ArrivalTime;
using wildfire::SpreadModel;

void test_default_arrivals() {
    FireState fire(3, 5);

    for (int row = 0; row < 3; ++row) {
        for (int col = 0; col < 5; ++col) {
            assert(
                fire.arrivalAt(row, col) ==
                FireState::Unreached
            );
        }
    }

    std::cout << "[PASS] Default arrival records\n";
}

void test_constructor_states() {
    const CellState states[] = {
        CellState::Unburned,
        CellState::Burning,
        CellState::Burned,
        CellState::NonBurnable,
        CellState::Excluded
    };

    const ArrivalTime expected[] = {
        FireState::Unreached,
        0,
        FireState::UnknownArrival,
        FireState::NonBurnable,
        FireState::Excluded
    };

    for (int i = 0; i < 5; ++i) {
        FireState fire(2, 3, states[i]);

        for (int row = 0; row < 2; ++row) {
            for (int col = 0; col < 3; ++col) {
                assert(
                    fire.arrivalAt(row, col) ==
                    expected[i]
                );
            }
        }
    }

    std::cout << "[PASS] All constructor states\n";
}

void test_mixed_initialization() {
    FireState fire(3, 3);

    fire.initializeCell(0, 0, CellState::Excluded);
    fire.initializeCell(1, 1, CellState::Burning);
    fire.initializeCell(1, 2, CellState::NonBurnable);
    fire.initializeCell(2, 0, CellState::Burned);

    assert(fire.arrivalAt(0, 0) == FireState::Excluded);
    assert(fire.arrivalAt(1, 1) == 0);
    assert(fire.arrivalAt(1, 2) == FireState::NonBurnable);
    assert(fire.arrivalAt(2, 0) == FireState::UnknownArrival);
    assert(fire.arrivalAt(0, 1) == FireState::Unreached);

    std::cout << "[PASS] Mixed initialization\n";
}

void test_initialization_overwrite() {
    FireState fire(1, 1);

    fire.initializeCell(0, 0, CellState::Burning);
    assert(fire.arrivalAt(0, 0) == 0);

    fire.initializeCell(0, 0, CellState::Unburned);
    assert(fire.arrivalAt(0, 0) == FireState::Unreached);

    fire.initializeCell(0, 0, CellState::Excluded);
    assert(fire.arrivalAt(0, 0) == FireState::Excluded);

    std::cout << "[PASS] Initialization overwrite\n";
}

void test_invalid_arrival_access() {
    FireState fire(3, 5);

    const int invalid[][2] = {
        {-1, 0},
        {0, -1},
        {3, 0},
        {0, 5}
    };

    for (const auto& position : invalid) {
        bool caught = false;

        try {
            fire.arrivalAt(position[0], position[1]);
        } catch (const std::out_of_range&) {
            caught = true;
        }

        assert(caught);
    }

    std::cout << "[PASS] Invalid arrival access rejected\n";
}

void test_uncommitted_state() {
    FireState fire(1, 2);

    fire.initializeCell(0, 0, CellState::Burning);
    fire.setNext(0, 1, CellState::Burning);

    assert(fire.timestep() == 0);
    assert(fire.arrivalAt(0, 0) == 0);
    assert(fire.arrivalAt(0, 1) == FireState::Unreached);

    std::cout << "[PASS] Uncommitted state ignored\n";
}


void test_committed_arrival() {
    FireState fire(1, 2);

    fire.initializeCell(0, 0, CellState::Burning);
    fire.setNext(0, 1, CellState::Burning);

    assert(fire.arrivalAt(0, 1) == FireState::Unreached);

    fire.advance();

    assert(fire.timestep() == 1);
    assert(fire.arrivalAt(0, 0) == 0);
    assert(fire.arrivalAt(0, 1) == 1);

    std::cout << "[PASS] Committed arrival recording\n";
}

void test_sequential_arrivals() {
    FireState fire(1, 5);
    SpreadModel model;

    fire.initializeCell(0, 0, CellState::Burning);

    for (int step = 0; step <= 4; ++step) {
        assert(
            fire.timestep() ==
            static_cast<std::size_t>(step)
        );

        for (int col = 0; col < 5; ++col) {
            const ArrivalTime expected =
                col <= step
                ? col
                : FireState::Unreached;

            assert(fire.arrivalAt(0, col) == expected);
        }

        if (step < 4) {
            model.step(fire);
        }
    }

    std::cout << "[PASS] Sequential arrival timesteps\n";
}

void test_permanent_arrival() {
    FireState fire(1, 1);

    fire.setNext(0, 0, CellState::Burning);
    fire.advance();

    assert(fire.arrivalAt(0, 0) == 1);

    fire.setNext(0, 0, CellState::Burned);
    fire.advance();

    assert(fire.arrivalAt(0, 0) == 1);

    fire.setNext(0, 0, CellState::Unburned);
    fire.advance();

    assert(fire.arrivalAt(0, 0) == 1);

    fire.setNext(0, 0, CellState::Burning);
    fire.advance();

    assert(fire.arrivalAt(0, 0) == 1);

    std::cout << "[PASS] Permanent first arrival\n";
}

void test_blocked_arrivals() {
    const CellState blockers[] = {
        CellState::NonBurnable,
        CellState::Excluded,
        CellState::Burned
    };

    const ArrivalTime expected[] = {
        FireState::NonBurnable,
        FireState::Excluded,
        FireState::UnknownArrival
    };

    SpreadModel model;

    for (int i = 0; i < 3; ++i) {
        FireState fire(1, 5);

        fire.initializeCell(0, 0, CellState::Burning);
        fire.initializeCell(0, 2, blockers[i]);

        for (int step = 0; step < 10; ++step) {
            model.step(fire);
        }

        assert(fire.arrivalAt(0, 0) == 0);
        assert(fire.arrivalAt(0, 1) == 1);
        assert(fire.arrivalAt(0, 2) == expected[i]);
        assert(fire.arrivalAt(0, 3) == FireState::Unreached);
        assert(fire.arrivalAt(0, 4) == FireState::Unreached);
    }

    std::cout << "[PASS] Blocked and unreachable arrivals\n";
}

void test_multiple_ignition_arrivals() {
    FireState fire(1, 7);
    SpreadModel model;

    fire.initializeCell(0, 0, CellState::Burning);
    fire.initializeCell(0, 6, CellState::Burning);

    const ArrivalTime expected[] = {
        0, 1, 2, 3, 2, 1, 0
    };

    for (int step = 0; step <= 3; ++step) {
        for (int col = 0; col < 7; ++col) {
            const ArrivalTime value =
                expected[col] <= step
                ? expected[col]
                : FireState::Unreached;

            assert(fire.arrivalAt(0, col) == value);
        }

        if (step < 3) {
            model.step(fire);
        }
    }

    std::cout << "[PASS] Multiple ignition arrivals\n";
}

void test_no_ignition_arrivals() {
    FireState fire(3, 5);
    SpreadModel model;

    for (int step = 0; step < 10; ++step) {
        model.step(fire);
    }

    for (int row = 0; row < 3; ++row) {
        for (int col = 0; col < 5; ++col) {
            assert(
                fire.arrivalAt(row, col) ==
                FireState::Unreached
            );
        }
    }

    std::cout << "[PASS] No spontaneous arrival\n";
}

void test_overwritten_next_state() {
    FireState fire(1, 1);

    fire.setNext(0, 0, CellState::Burning);
    fire.setNext(0, 0, CellState::Unburned);

    fire.advance();

    assert(fire.timestep() == 1);
    assert(fire.arrivalAt(0, 0) == FireState::Unreached);

    std::cout << "[PASS] Cancelled ignition not recorded\n";
}

int main() {
    std::cout << "========== ARRIVAL TIME TESTS ==========\n";

    test_default_arrivals();
    test_constructor_states();
    test_mixed_initialization();
    test_initialization_overwrite();
    test_invalid_arrival_access();
    test_uncommitted_state();

    test_committed_arrival();
    test_sequential_arrivals();
    test_permanent_arrival();
    test_blocked_arrivals();
    test_multiple_ignition_arrivals();
    test_no_ignition_arrivals();
    test_overwritten_next_state();

    std::cout << "\nALL ARRIVAL TIME TESTS PASSED\n";

    return 0;
}
