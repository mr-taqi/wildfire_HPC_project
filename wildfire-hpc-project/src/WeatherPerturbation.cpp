#include "WeatherPerturbation.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <fstream>
#include <iomanip>
#include <limits>
#include <locale>
#include <set>
#include <sstream>
#include <stdexcept>
#include <utility>

namespace wildfire {
namespace {
using Parameters = WeatherPerturbationParameters;
using Field = std::pair<const char*, double Parameters::*>;
constexpr std::array<Field, 3> fields{{
    {"wind_speed_multiplier", &Parameters::wind_speed_multiplier},
    {"wind_direction_offset_deg", &Parameters::wind_direction_offset_deg},
    {"relative_humidity_offset_pp", &Parameters::relative_humidity_offset_pp}
}};
constexpr double pi = 3.14159265358979323846;

void validate(const Parameters& p) {
    if (!std::isfinite(p.wind_speed_multiplier) || p.wind_speed_multiplier < 0.0)
        throw std::invalid_argument("Wind multiplier must be finite and nonnegative");
    if (!std::isfinite(p.wind_direction_offset_deg) ||
        std::abs(p.wind_direction_offset_deg) > 180.0)
        throw std::invalid_argument("Wind rotation must be within [-180, 180] degrees");
    if (!std::isfinite(p.relative_humidity_offset_pp) ||
        std::abs(p.relative_humidity_offset_pp) > 100.0)
        throw std::invalid_argument("Humidity offset must be within [-100, 100] pp");
}

std::string trim(const std::string& text) {
    const auto first = text.find_first_not_of(" \t\r\n");
    if (first == std::string::npos) return {};
    return text.substr(first, text.find_last_not_of(" \t\r\n") - first + 1);
}
} // namespace

WeatherPerturbationParameters parseWeatherPerturbation(std::istream& input) {
    Parameters result{};
    std::set<std::string> seen;
    std::string line;
    std::size_t number = 0;
    while (std::getline(input, line)) {
        ++number;
        line = trim(line.substr(0, line.find('#')));
        if (line.empty()) continue;
        const auto eq = line.find('=');
        const auto error = [&](const std::string& detail) {
            return std::invalid_argument("Weather line " + std::to_string(number) + ": " + detail);
        };
        if (eq == std::string::npos) throw error("expected key=value");
        const auto key = trim(line.substr(0, eq));
        double Parameters::*member = nullptr;
        for (const auto& field : fields)
            if (key == field.first) member = field.second;
        if (!member) throw error("unknown key: " + key);
        if (!seen.insert(key).second) throw error("duplicate key: " + key);
        std::istringstream parser(trim(line.substr(eq + 1)));
        parser.imbue(std::locale::classic());
        double parsed = 0.0;
        if (!(parser >> parsed) || !std::isfinite(parsed))
            throw error("invalid number: " + key);
        parser >> std::ws;
        if (!parser.eof()) throw error("trailing content: " + key);
        result.*member = parsed;
    }
    if (input.bad() || !input.eof())
        throw std::runtime_error("Weather configuration read failed");
    for (const auto& field : fields)
        if (!seen.count(field.first))
            throw std::invalid_argument("Missing weather key: " + std::string(field.first));
    validate(result);
    return result;
}

WeatherPerturbationParameters loadWeatherPerturbation(const std::string& path) {
    std::ifstream input(path);
    if (!input.is_open()) throw std::runtime_error("Cannot open weather configuration: " + path);
    return parseWeatherPerturbation(input);
}

void writeWeatherPerturbation(std::ostream& output, const Parameters& parameters) {
    validate(parameters);
    std::ostringstream text;
    text.imbue(std::locale::classic());
    text << std::setprecision(std::numeric_limits<double>::max_digits10);
    for (const auto& field : fields)
        text << field.first << '=' << parameters.*field.second << '\n';
    output << text.str();
    if (!output) throw std::runtime_error("Weather configuration write failed");
}

WeatherPerturbation::WeatherPerturbation(Parameters parameters)
    : parameters_(parameters) {
    validate(parameters_);
    const double angle = parameters_.wind_direction_offset_deg;
    // Exact cardinal rotations avoid residual components near zero.
    if (angle == 90.0) { cosine_ = 0.0; sine_ = 1.0; }
    else if (angle == -90.0) { cosine_ = 0.0; sine_ = -1.0; }
    else if (std::abs(angle) == 180.0) { cosine_ = -1.0; sine_ = 0.0; }
    else if (angle != 0.0) {
        const double radians = angle * pi / 180.0;
        cosine_ = std::cos(radians);
        sine_ = std::sin(radians);
    }
}

const WeatherPerturbationParameters& WeatherPerturbation::parameters() const noexcept {
    return parameters_;
}

LocalWeather WeatherPerturbation::apply(const LocalWeather& original) const {
    const double m = parameters_.wind_speed_multiplier;
    const double angle = parameters_.wind_direction_offset_deg;
    const double offset = parameters_.relative_humidity_offset_pp;
    // No validation or recomputation of legacy weather in the identity path.
    if (m == 1.0 && angle == 0.0 && offset == 0.0) return original;

    LocalWeather result = original;
    if (m != 1.0 || angle != 0.0) {
        const auto transform = [&](double east, double north) {
            if (!std::isfinite(east) || !std::isfinite(north))
                throw std::invalid_argument("Nonfinite original wind component");
            if (m == 0.0) return std::pair<double, double>{0.0, 0.0};
            const double e = angle == 0.0 ? m * east :
                m * (east * cosine_ + north * sine_);
            const double n = angle == 0.0 ? m * north :
                m * (-east * sine_ + north * cosine_);
            if (!std::isfinite(e) || !std::isfinite(n))
                throw std::overflow_error("Perturbed wind component overflow");
            return std::pair<double, double>{e, n};
        };
        const auto geographic = transform(original.u10, original.v10);
        const auto projected = transform(original.east_grid, original.north_grid);
        result.u10 = geographic.first;
        result.v10 = geographic.second;
        result.east_grid = projected.first;
        result.north_grid = projected.second;
        result.wind_speed = std::hypot(result.u10, result.v10);
        if (!std::isfinite(result.wind_speed) ||
            !std::isfinite(std::hypot(result.east_grid, result.north_grid)))
            throw std::overflow_error("Perturbed wind magnitude overflow");
    }
    if (offset != 0.0) {
        const double rh = original.relative_humidity;
        if (!std::isfinite(rh) || rh < 0.0 || rh > 100.0)
            throw std::invalid_argument("Original humidity outside [0, 100]");
        result.relative_humidity = std::clamp(rh + offset, 0.0, 100.0);
    }
    return result;
}

} // namespace wildfire
