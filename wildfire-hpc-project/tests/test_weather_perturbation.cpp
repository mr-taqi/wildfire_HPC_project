#include "WeatherPerturbation.hpp"

#include <array>
#include <cmath>
#include <cstring>
#include <iostream>
#include <limits>
#include <sstream>
#include <stdexcept>
#include <string>

using namespace wildfire;

namespace {
void require(bool condition, const char* message) {
    if (!condition) throw std::runtime_error(message);
}

void close(double actual, double expected) {
    require(std::isfinite(actual) && std::abs(actual - expected) <= 1e-12,
            "Numerical comparison failed");
}

std::array<double, 9> values(const LocalWeather& w) {
    return {w.u10, w.v10, w.temperature_k, w.dewpoint_k, w.east_grid,
            w.north_grid, w.wind_speed, w.temperature_c, w.relative_humidity};
}

void exact(const LocalWeather& a, const LocalWeather& b) {
    const auto av = values(a);
    const auto bv = values(b);
    for (std::size_t i = 0; i < av.size(); ++i)
        require(std::memcmp(&av[i], &bv[i], sizeof(double)) == 0,
                "Weather field changed unexpectedly");
}

WeatherPerturbationParameters parse(const std::string& text) {
    std::istringstream input(text);
    return parseWeatherPerturbation(input);
}

template<typename Exception, typename Function>
void rejects(Function function) {
    try { function(); }
    catch (const Exception&) { return; }
    throw std::runtime_error("Invalid input accepted");
}
} // namespace

int main(int argc, char** argv) {
    try {
        // Grid frame rotated 90 degrees clockwise from geographic frame.
        const LocalWeather original{3.0, 4.0, 300.0, 290.0, 4.0, -3.0,
                                    5.0, 26.85, 60.0};
        exact(WeatherPerturbation{}.apply(original), original);
        auto unusual = original;
        unusual.u10 = -0.0;
        exact(WeatherPerturbation{}.apply(unusual), unusual);

        auto expected = original;
        expected.u10 = 6.0; expected.v10 = 8.0;
        expected.east_grid = 8.0; expected.north_grid = -6.0;
        expected.wind_speed = 10.0;
        exact(WeatherPerturbation({2.0, 0.0, 0.0}).apply(original), expected);

        for (const double angle : {90.0, -90.0, 180.0, -180.0}) {
            const auto w = WeatherPerturbation({1.0, angle, 0.0}).apply(original);
            if (angle == 90.0) { close(w.u10, 4); close(w.v10, -3); }
            else if (angle == -90.0) { close(w.u10, -4); close(w.v10, 3); }
            else { close(w.u10, -3); close(w.v10, -4); }
            close(w.east_grid, w.v10);
            close(w.north_grid, -w.u10);
            close(w.wind_speed, 5);
            close(w.relative_humidity, 60);
        }

        const auto mixed = WeatherPerturbation({1.25, 30.0, -10.0}).apply(original);
        close(mixed.u10, 1.25 * (3.0 * std::sqrt(3.0)/2.0 + 2.0));
        close(mixed.v10, 1.25 * (-1.5 + 4.0 * std::sqrt(3.0)/2.0));
        close(mixed.east_grid, mixed.v10);
        close(mixed.north_grid, -mixed.u10);
        close(mixed.wind_speed, 6.25);
        close(mixed.relative_humidity, 50);
        require(mixed.temperature_k == original.temperature_k &&
                mixed.dewpoint_k == original.dewpoint_k &&
                mixed.temperature_c == original.temperature_c, "Thermal fields changed");
        const auto repeat = WeatherPerturbation({1.25, 30.0, -10.0}).apply(original);
        exact(mixed, repeat);

        const auto zero = WeatherPerturbation({0.0, 30.0, 0.0}).apply(original);
        close(zero.u10, 0); close(zero.v10, 0);
        close(zero.east_grid, 0); close(zero.north_grid, 0); close(zero.wind_speed, 0);
        auto calm = original;
        calm.u10 = calm.v10 = calm.east_grid = calm.north_grid = calm.wind_speed = 0;
        const auto rotated_calm = WeatherPerturbation({2.0, 27.0, 0.0}).apply(calm);
        close(rotated_calm.wind_speed, 0);
        close(rotated_calm.east_grid, 0);
        close(rotated_calm.north_grid, 0);

        for (const auto offset : {-100.0, -10.0, 10.0, 100.0}) {
            expected = original;
            expected.relative_humidity = offset == -100 ? 0 :
                offset == -10 ? 50 : offset == 10 ? 70 : 100;
            exact(WeatherPerturbation({1.0, 0.0, offset}).apply(original), expected);
        }

        const double inf = std::numeric_limits<double>::infinity();
        const double nan = std::numeric_limits<double>::quiet_NaN();
        for (const auto& p : std::array<WeatherPerturbationParameters, 7>{{
            {-1,0,0}, {inf,0,0}, {nan,0,0}, {1,181,0}, {1,-181,0},
            {1,0,101}, {1,0,-101}
        }}) rejects<std::invalid_argument>([&] { (void)WeatherPerturbation(p); });
        auto invalid = original;
        invalid.u10 = nan;
        rejects<std::invalid_argument>([&] { (void)WeatherPerturbation({2,0,0}).apply(invalid); });
        invalid = original;
        invalid.relative_humidity = 101;
        rejects<std::invalid_argument>([&] { (void)WeatherPerturbation({1,0,-10}).apply(invalid); });
        rejects<std::overflow_error>([&] {
            (void)WeatherPerturbation({std::numeric_limits<double>::max(),0,0}).apply(original);
        });

        std::ostringstream output;
        writeWeatherPerturbation(output, {1.2345678901234567, -30, 10});
        const auto serialized = output.str();
        std::ostringstream roundtrip;
        writeWeatherPerturbation(roundtrip, parse("# comment\r\n" + serialized));
        require(serialized == roundtrip.str(), "Configuration round-trip failed");
        const std::string baseline =
            "wind_speed_multiplier=1\nwind_direction_offset_deg=0\nrelative_humidity_offset_pp=0\n";
        exact(WeatherPerturbation(parse(baseline)).apply(original), original);
        if (argc == 2)
            exact(WeatherPerturbation(loadWeatherPerturbation(argv[1])).apply(original), original);
        else require(argc == 1, "Expected optional identity configuration path");
        const auto spaced = parse(" wind_speed_multiplier = 1.25 # scale\r\n"
                                  "wind_direction_offset_deg = -30\r\n"
                                  "relative_humidity_offset_pp = 4\r\n");
        close(spaced.wind_speed_multiplier, 1.25);
        close(spaced.wind_direction_offset_deg, -30);
        close(spaced.relative_humidity_offset_pp, 4);
        for (const auto& bad : {baseline + "wind_speed_multiplier=1\n",
            baseline + "unknown=2\n", baseline.substr(baseline.find('\n')+1),
            baseline + "bad line\n", std::string("")})
            rejects<std::invalid_argument>([&] { (void)parse(bad); });
        for (const std::string bad : {"nan", "inf", "-1", "1junk", "1,25", "", "1=2", "1e999"}) {
            const auto text = "wind_speed_multiplier=" + bad + "\n" +
                baseline.substr(baseline.find('\n') + 1);
            rejects<std::invalid_argument>([&] { (void)parse(text); });
        }

        exact(original, LocalWeather{3,4,300,290,4,-3,5,26.85,60});
        std::cout << "[PASS] Identity, scaling, rotation, frame consistency, calm wind, "
                     "humidity, thermal fields, invalid inputs, overflow and strict config\n";
    } catch (const std::exception& e) {
        std::cerr << e.what() << '\n';
        return 1;
    }
}
