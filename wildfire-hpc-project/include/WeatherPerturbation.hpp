#pragma once

#include "WeatherData.hpp"

#include <iosfwd>
#include <string>

namespace wildfire {

struct WeatherPerturbationParameters {
    double wind_speed_multiplier = 1.0;
    double wind_direction_offset_deg = 0.0;
    double relative_humidity_offset_pp = 0.0;
};

WeatherPerturbationParameters parseWeatherPerturbation(std::istream& input);
WeatherPerturbationParameters loadWeatherPerturbation(const std::string& path);
void writeWeatherPerturbation(
    std::ostream& output, const WeatherPerturbationParameters& parameters);

// Immutable, reusable transformation of an already interpolated sample.
class WeatherPerturbation {
public:
    explicit WeatherPerturbation(WeatherPerturbationParameters parameters = {});
    LocalWeather apply(const LocalWeather& original) const;
    const WeatherPerturbationParameters& parameters() const noexcept;

private:
    WeatherPerturbationParameters parameters_;
    double cosine_ = 1.0;
    double sine_ = 0.0;
};

} // namespace wildfire
