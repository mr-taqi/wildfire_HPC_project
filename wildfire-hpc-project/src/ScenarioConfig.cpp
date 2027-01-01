#include "ScenarioConfig.hpp"

#include <array>
#include <cmath>
#include <fstream>
#include <iomanip>
#include <limits>
#include <locale>
#include <set>
#include <sstream>
#include <stdexcept>
#include <string>
#include <utility>

namespace wildfire {
namespace {
using Field = std::pair<const char*, double SpreadParameters::*>;
constexpr std::array<Field, 8> fields{{
    {"reference_rate", &SpreadParameters::reference_rate},
    {"wind_coefficient", &SpreadParameters::wind_coefficient},
    {"slope_coefficient", &SpreadParameters::slope_coefficient},
    {"humidity_coefficient", &SpreadParameters::humidity_coefficient},
    {"reference_humidity", &SpreadParameters::reference_humidity},
    {"maximum_rate", &SpreadParameters::maximum_rate},
    {"diagonal_minimum_wind", &SpreadParameters::diagonal_minimum_wind},
    {"diagonal_maximum_angle", &SpreadParameters::diagonal_maximum_angle}
}};

std::string trim(const std::string& text) {
    const auto first = text.find_first_not_of(" \t\r\n");
    if (first == std::string::npos) return {};
    return text.substr(first, text.find_last_not_of(" \t\r\n") - first + 1);
}
} // namespace

SpreadParameters parseScenario(std::istream& input) {
    SpreadParameters result{};
    std::set<std::string> seen;
    std::string line;
    std::size_t number = 0;
    while (std::getline(input, line)) {
        ++number;
        line = trim(line.substr(0, line.find('#')));
        if (line.empty()) continue;
        const auto eq = line.find('=');
        const auto error = [&] (const std::string& detail) {
            return std::invalid_argument("Scenario line " + std::to_string(number) + ": " + detail);
        };
        if (eq == std::string::npos) throw error("expected key=value");
        const auto key = trim(line.substr(0, eq));
        const auto value = trim(line.substr(eq + 1));
        double SpreadParameters::*member = nullptr;
        for (const auto& field : fields) {
            if (key == field.first) member = field.second;
        }
        if (!member) throw error("unknown key: " + key);
        if (!seen.insert(key).second) throw error("duplicate key: " + key);
        std::istringstream parser(value);
        parser.imbue(std::locale::classic());
        double parsed = 0.0;
        if (!(parser >> parsed) || !std::isfinite(parsed)) throw error("invalid number: " + key);
        parser >> std::ws;
        if (!parser.eof()) throw error("trailing content: " + key);
        result.*member = parsed;
    }
    if (input.bad() || !input.eof()) throw std::runtime_error("Scenario read failed");
    for (const auto& field : fields) {
        if (!seen.count(field.first)) throw std::invalid_argument("Missing scenario key: " + std::string(field.first));
    }
    // Reuse the validated engine's parameter contract, rather than duplicating it.
    const EnvironmentalSpread validated(result);
    return validated.parameters();
}

SpreadParameters loadScenario(const std::string& path) {
    std::ifstream input(path);
    if (!input.is_open()) throw std::runtime_error("Cannot open scenario: " + path);
    return parseScenario(input);
}

void writeScenario(std::ostream& output, const SpreadParameters& parameters) {
    const EnvironmentalSpread validated(parameters);
    std::ostringstream text;
    text.imbue(std::locale::classic());
    text << std::setprecision(std::numeric_limits<double>::max_digits10);
    for (const auto& field : fields) text << field.first << '=' << validated.parameters().*field.second << '\n';
    output << text.str();
}

} // namespace wildfire
