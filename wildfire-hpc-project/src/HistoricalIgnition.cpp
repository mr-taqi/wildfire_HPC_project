#include "HistoricalIgnition.hpp"

#include <charconv>
#include <fstream>
#include <set>
#include <stdexcept>
#include <string_view>
#include <utility>

namespace wildfire {

namespace {

std::ptrdiff_t parseIndex(std::string_view value) {

    std::ptrdiff_t index = 0;

    const auto result = std::from_chars(
        value.data(),
        value.data() + value.size(),
        index
    );

    if (result.ec != std::errc{} ||
        result.ptr != value.data() + value.size() ||
        index < 0) {

        throw std::runtime_error(
            "Invalid ignition index"
        );
    }

    return index;
}

void removeCarriageReturn(std::string& line) {

    if (!line.empty() && line.back() == '\r') {
        line.pop_back();
    }
}

} // namespace

std::vector<IgnitionCell> loadHistoricalIgnitions(
    const std::string& path
) {

    std::ifstream input(path);

    if (!input) {
        throw std::runtime_error(
            "Cannot open ignition file: " + path
        );
    }

    std::string line;

    if (!std::getline(input, line)) {
        throw std::runtime_error(
            "Empty ignition file"
        );
    }

    removeCarriageReturn(line);

    if (line != "row,col") {
        throw std::runtime_error(
            "Expected ignition CSV header: row,col"
        );
    }

    std::vector<IgnitionCell> cells;

    std::set<
        std::pair<std::ptrdiff_t, std::ptrdiff_t>
    > seen;

    std::size_t line_number = 1;

    while (std::getline(input, line)) {

        ++line_number;

        removeCarriageReturn(line);

        const auto separator = line.find(',');

        if (separator == std::string::npos ||
            line.find(',', separator + 1)
                != std::string::npos) {

            throw std::runtime_error(
                "Invalid ignition CSV line: "
                + std::to_string(line_number)
            );
        }

        const std::string_view view(line);

        const auto row = parseIndex(
            view.substr(0, separator)
        );

        const auto col = parseIndex(
            view.substr(separator + 1)
        );

        if (!seen.emplace(row, col).second) {

            throw std::runtime_error(
                "Duplicate ignition cell at line: "
                + std::to_string(line_number)
            );
        }

        cells.push_back({row, col});
    }

    if (input.bad()) {
        throw std::runtime_error(
            "Error reading ignition file"
        );
    }

    if (cells.empty()) {
        throw std::runtime_error(
            "No ignition cells supplied"
        );
    }

    return cells;
}

void initializeHistoricalIgnitions(
    FireState& fire,
    const std::vector<IgnitionCell>& cells
) {

    if (fire.timestep() != 0) {

        throw std::logic_error(
            "Historical initialization requires timestep zero"
        );
    }

    if (cells.empty()) {
        throw std::invalid_argument(
            "Empty historical ignition list"
        );
    }

    std::set<
        std::pair<std::ptrdiff_t, std::ptrdiff_t>
    > seen;

    // Validate every ignition before modifying any cell.

    for (const auto& cell : cells) {

        if (!fire.current().inBounds(
                cell.row, cell.col)) {

            throw std::out_of_range(
                "Ignition cell outside simulation grid"
            );
        }

        if (!seen.emplace(cell.row, cell.col).second) {

            throw std::invalid_argument(
                "Duplicate historical ignition cell"
            );
        }

        if (fire.current().at(cell.row, cell.col)
                != CellState::Unburned ||

            fire.next().at(cell.row, cell.col)
                != CellState::Unburned ||

            fire.arrivalAt(cell.row, cell.col)
                != FireState::Unreached) {

            throw std::invalid_argument(
                "Historical ignition requires an unburned cell"
            );
        }
    }

    // Mutate both buffers and arrival records only
    // after the entire input has been validated.

    for (const auto& cell : cells) {

        fire.initializeCell(
            cell.row,
            cell.col,
            CellState::Burning
        );
    }
}

} // namespace wildfire
