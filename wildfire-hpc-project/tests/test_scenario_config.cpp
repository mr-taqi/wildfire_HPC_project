#include "ScenarioConfig.hpp"

#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>

using namespace wildfire;

void require(bool condition, const char* message) {
    if (!condition) throw std::runtime_error(message);
}

SpreadParameters parse(const std::string& text) {
    std::istringstream input(text);
    return parseScenario(input);
}

void rejects(const std::string& text) {
    try { (void)parse(text); }
    catch (const std::invalid_argument&) { return; }
    throw std::runtime_error("Invalid scenario accepted: " + text);
}

int main() {
    try {
        std::ostringstream output;
        writeScenario(output, SpreadParameters{});
        const auto baseline = output.str();
        std::ostringstream roundtrip;
        writeScenario(roundtrip, parse("# comment\r\n" + baseline));
        require(roundtrip.str() == baseline, "Round-trip mismatch");
        auto modify = [&](const std::string& key, const std::string& value) {
            auto result = baseline;
            const auto pos = result.find(key + '=');
            require(pos != std::string::npos, "Unknown test key");
            result.replace(pos, result.find('\n', pos) - pos, key + '=' + value);
            return result;
        };
        require(parse(modify("reference_rate", "0.20")).reference_rate == 0.20, "Override failed");
        rejects(baseline + "reference_rate=0.1\n");
        rejects(baseline + "unrecognized=1\n");
        rejects(baseline.substr(baseline.find('\n') + 1));
        rejects(modify("reference_rate", "0"));
        rejects(modify("reference_rate", "2"));
        rejects(modify("reference_rate", "nan"));
        rejects(modify("reference_rate", "inf"));
        rejects(modify("reference_rate", "0.1junk"));
        rejects(modify("reference_rate", "0,1"));
        rejects(modify("wind_coefficient", "-1"));
        rejects(modify("slope_coefficient", "-1"));
        rejects(modify("humidity_coefficient", "-1"));
        rejects(modify("reference_humidity", "101"));
        rejects(modify("maximum_rate", "0.01"));
        rejects(modify("diagonal_minimum_wind", "0"));
        rejects(modify("diagonal_maximum_angle", "91"));
        std::cout << "[PASS] Scenario round-trip, override, 16 invalid scenarios rejected\n";
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
