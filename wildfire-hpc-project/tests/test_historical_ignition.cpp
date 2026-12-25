#include "HistoricalIgnition.hpp"
#include "SequentialRunner.hpp"

#include <cassert>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

using namespace wildfire;

template<class Function>
void expectFailure(
    Function function,
    const std::string& label
) {

    bool rejected = false;

    try {
        function();
    } catch (const std::exception&) {
        rejected = true;
    }

    assert(rejected);

    std::cout << "[PASS] " << label << '\n';
}

int main() {

    FireState fire(5, 5);

    fire.initializeCell(
        0, 0, CellState::Excluded
    );

    fire.initializeCell(
        0, 1, CellState::NonBurnable
    );

    expectFailure(
        [&] {
            initializeHistoricalIgnitions(
                fire, {{-1, 1}}
            );
        },
        "Negative row rejected"
    );

    expectFailure(
        [&] {
            initializeHistoricalIgnitions(
                fire, {{5, 1}}
            );
        },
        "Upper row boundary rejected"
    );

    expectFailure(
        [&] {
            initializeHistoricalIgnitions(
                fire, {{1, -1}}
            );
        },
        "Negative column rejected"
    );

    expectFailure(
        [&] {
            initializeHistoricalIgnitions(
                fire, {{1, 5}}
            );
        },
        "Upper column boundary rejected"
    );

    expectFailure(
        [&] {
            initializeHistoricalIgnitions(
                fire, {{0, 0}}
            );
        },
        "Excluded cell rejected"
    );

    expectFailure(
        [&] {
            initializeHistoricalIgnitions(
                fire, {{0, 1}}
            );
        },
        "Non-burnable cell rejected"
    );

    expectFailure(
        [&] {
            initializeHistoricalIgnitions(
                fire, {{2, 2}, {2, 2}}
            );
        },
        "Duplicate cell rejected"
    );

    expectFailure(
        [&] {
            initializeHistoricalIgnitions(
                fire, {}
            );
        },
        "Empty ignition list rejected"
    );

    expectFailure(
        [&] {
            initializeHistoricalIgnitions(
                fire, {{2, 2}, {0, 0}}
            );
        },
        "Mixed valid and invalid input rejected"
    );

    assert(
        fire.current().at(2, 2)
            == CellState::Unburned
    );

    assert(
        fire.next().at(2, 2)
            == CellState::Unburned
    );

    assert(
        fire.arrivalAt(2, 2)
            == FireState::Unreached
    );

    std::cout
        << "[PASS] Failed initialization leaves grid unchanged\n";

    initializeHistoricalIgnitions(
        fire, {{2, 2}, {4, 4}}
    );

    for (const auto& cell :
            std::vector<IgnitionCell>{{2, 2}, {4, 4}}) {

        assert(
            fire.current().at(cell.row, cell.col)
                == CellState::Burning
        );

        assert(
            fire.next().at(cell.row, cell.col)
                == CellState::Burning
        );

        assert(
            fire.arrivalAt(cell.row, cell.col) == 0
        );
    }

    assert(fire.timestep() == 0);

    std::cout
        << "[PASS] Multiple sources initialize both buffers\n";

    std::cout
        << "[PASS] Initial arrival records equal zero\n";

    expectFailure(
        [&] {
            initializeHistoricalIgnitions(
                fire, {{2, 2}}
            );
        },
        "Already burning cell rejected"
    );

    SequentialRunner runner;

    runner.run(fire, 1);

    // The deterministic baseline retains burning cells.
    assert(
        fire.current().at(2, 2)
            == CellState::Burning
    );

    assert(
        fire.current().at(2, 3)
            == CellState::Burning
    );

    assert(fire.arrivalAt(2, 2) == 0);
    assert(fire.arrivalAt(2, 3) == 1);

    std::cout
        << "[PASS] Historical ignition propagates correctly\n";

    expectFailure(
        [&] {
            initializeHistoricalIgnitions(
                fire, {{1, 1}}
            );
        },
        "Initialization after timestep zero rejected"
    );

    const auto path =
        std::filesystem::current_path() /
        "historical_ignition_test_fixture.csv";

    if (std::filesystem::exists(path)) {
        throw std::runtime_error(
            "Test fixture already exists"
        );
    }

    struct FixtureCleanup {
        std::filesystem::path path;

        ~FixtureCleanup() {
            std::error_code error;
            std::filesystem::remove(path, error);
        }
    } cleanup{path};

    auto writeFixture = [&](const std::string& content) {

        std::ofstream output(path);

        if (!output) {
            throw std::runtime_error(
                "Cannot create test fixture"
            );
        }

        output << content;
        output.close();

        if (!output) {
            throw std::runtime_error(
                "Cannot write test fixture"
            );
        }
    };

    writeFixture("row,col\r\n2,3\r\n4,1\r\n");

    const auto loaded =
        loadHistoricalIgnitions(path.string());

    assert(loaded.size() == 2);
    assert(loaded[0].row == 2);
    assert(loaded[0].col == 3);
    assert(loaded[1].row == 4);
    assert(loaded[1].col == 1);

    std::cout
        << "[PASS] Valid CSV with CRLF line endings loaded\n";

    const std::vector<std::string> invalid = {
        "",
        "col,row\n2,3\n",
        "row,col\n",
        "row,col\n2\n",
        "row,col\n2,3,4\n",
        "row,col\n-2,3\n",
        "row,col\n2,x\n",
        "row,col\n2,3\n2,3\n",
        "row,col\n2,3xyz\n",
        "row,col\n,3\n",
        "row,col\n999999999999999999999999999,3\n"
    };

    for (std::size_t i = 0; i < invalid.size(); ++i) {

        writeFixture(invalid[i]);

        expectFailure(
            [&] {
                loadHistoricalIgnitions(path.string());
            },
            "Malformed CSV case " + std::to_string(i + 1)
        );
    }

    std::filesystem::remove(path);

    expectFailure(
        [&] {
            loadHistoricalIgnitions(path.string());
        },
        "Missing CSV rejected"
    );

    std::cout
        << "\nALL HISTORICAL IGNITION TESTS PASSED\n";

    return 0;
}
