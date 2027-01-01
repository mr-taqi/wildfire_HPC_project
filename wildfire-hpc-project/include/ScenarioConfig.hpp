#pragma once

#include "EnvironmentalSpread.hpp"

#include <iosfwd>
#include <string>

namespace wildfire {

// A complete, explicit set of the existing environmental model coefficients.
SpreadParameters parseScenario(std::istream& input);
SpreadParameters loadScenario(const std::string& path);
void writeScenario(std::ostream& output, const SpreadParameters& parameters);

} // namespace wildfire
