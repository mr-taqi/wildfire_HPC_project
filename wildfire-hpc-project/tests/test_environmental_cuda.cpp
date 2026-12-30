#include "CUDAEnvironmentalRunner.hpp"

#include <algorithm>
#include <cmath>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <vector>

using namespace wildfire;

namespace {
std::uint64_t discrete = 0;
std::uint64_t floating = 0;
double max_error = 0.0;

void check(bool ok, const char* message) {
    if (!ok) throw std::runtime_error(message);
}

LocalWeather neutral(std::uint32_t) {
    LocalWeather w{};
    w.relative_humidity = 50.0;
    return w;
}

void compare(const FireState& fire, const EnvironmentalRunner& cpu,
             const CUDAEnvironmentalRunner& gpu) {
    const auto observed = gpu.download(true);
    const auto rows = fire.current().rows();
    const auto cols = fire.current().cols();
    check(cpu.elapsedSeconds() == gpu.elapsedSeconds(), "Clock mismatch");
    for (std::size_t i = 0; i < rows * cols; ++i) {
        check(fire.current().at(i / cols, i % cols) == observed.states[i],
              "Fire-state mismatch");
        check(fire.arrivalAt(i / cols, i % cols) == observed.arrivals[i],
              "Arrival mismatch");
        discrete += 2;
        for (unsigned d = 0; d < 8; ++d) {
            const double a = cpu.progressAt(i, d);
            const double b = observed.progress[i * 8 + d];
            const double error = std::abs(a - b);
            check(std::isfinite(b) && error <= 1e-8, "Edge-progress mismatch");
            max_error = std::max(max_error, error);
            ++floating;
        }
    }
}

void runCase(FireState fire, const std::vector<EnvironmentalCell>& env,
             double width, double height, double dt, unsigned steps,
             unsigned block, bool changing) {
    EnvironmentalRunner cpu(fire.current().rows(), fire.current().cols(),
                            width, height, dt, env, SpreadParameters{});
    CUDAEnvironmentalRunner gpu(fire, width, height, dt, env,
                                SpreadParameters{}, block);
    compare(fire, cpu, gpu);

    // Invalid weather must reject the step without changing any state.
    if (changing) {
        bool rejected = false;
        try {
            gpu.step([](std::uint32_t) {
                auto w = neutral(0);
                w.relative_humidity = std::numeric_limits<double>::quiet_NaN();
                return w;
            });
        } catch (const std::invalid_argument&) { rejected = true; }
        check(rejected, "Invalid weather accepted");
        compare(fire, cpu, gpu);
    }

    for (unsigned k = 0; k < steps; ++k) {
        const auto weather = [=](std::uint32_t t) {
            auto w = neutral(t);
            if (changing) {
                w.east_grid = static_cast<double>(t % 9) - 4.0;
                w.north_grid = static_cast<double>(k % 11) - 5.0;
                w.relative_humidity = 20.0 + static_cast<double>((t + k) % 60);
            }
            return w;
        };
        std::vector<std::uint32_t> cpu_order, gpu_order;
        const auto a = cpu.step(fire, [&](std::uint32_t t) {
            cpu_order.push_back(t);
            return weather(t);
        });
        const auto b = gpu.step([&](std::uint32_t t) {
            gpu_order.push_back(t);
            return weather(t);
        });
        check(cpu_order == gpu_order, "Weather candidate order mismatch");
        check(a.timestep == b.timestep && a.elapsed_seconds == b.elapsed_seconds
              && a.newly_ignited == b.newly_ignited, "Step result mismatch");
        compare(fire, cpu, gpu);
    }
    std::cout << "[PASS] " << fire.current().rows() << "x"
              << fire.current().cols() << ", steps=" << steps
              << ", block=" << block << "\n";
}

void controlled() {
    FireState fire(1, 3);
    fire.initializeCell(0, 0, CellState::Burning);
    const std::vector<EnvironmentalCell> env(3, {1000.0, 1});
    CUDAEnvironmentalRunner gpu(fire, 30, 30, 30, env, SpreadParameters{});
    for (unsigned k = 1; k <= 20; ++k) {
        gpu.step(neutral);
        const auto s = gpu.download(true);
        check(s.arrivals[0] == 0, "Initial arrival changed");
        check(s.arrivals[1] == (k >= 10 ? 10 : FireState::Unreached),
              "First edge arrival incorrect");
        check(s.arrivals[2] == (k >= 20 ? 20 : FireState::Unreached),
              "Second edge arrival incorrect");
    }
    std::cout << "[PASS] Independent physical arrival / no same-step cascade\n";
}

void rejection() {
    FireState fire(1, 3);
    fire.initializeCell(0, 1, CellState::Burning);
    const std::vector<EnvironmentalCell> env(3, {1000.0, 5});
    SpreadParameters p{};
    p.reference_rate = std::numeric_limits<double>::denorm_min();
    EnvironmentalRunner cpu(1, 3, 30, 30, 30, env, p);
    CUDAEnvironmentalRunner gpu(fire, 30, 30, 30, env, p);
    bool rejected = false;
    try { gpu.step(neutral); }
    catch (const std::invalid_argument&) { rejected = true; }
    check(rejected, "Underflowing spread rate accepted");
    compare(fire, cpu, gpu);

    auto inconsistent = env;
    inconsistent[0].fuel = 6;
    CUDAEnvironmentalRunner invalid(fire, 30, 30, 30, inconsistent, SpreadParameters{});
    bool state_rejected = false;
    try { invalid.step(neutral); }
    catch (const std::invalid_argument&) { state_rejected = true; }
    check(state_rejected, "Invalid state/fuel relationship accepted");
    check(invalid.elapsedSeconds() == 0, "Rejected step advanced clock");
    std::cout << "[PASS] Invalid model inputs rejected before commit\n";
}
} // namespace

int main() {
    try {
        controlled();
        rejection();
        {
            FireState fire(1, 3);
            fire.initializeCell(0, 0, CellState::Burning);
            fire.initializeCell(0, 2, CellState::Burning);
            runCase(fire, std::vector<EnvironmentalCell>(3, {1000.0, 1}),
                    30, 30, 30, 12, 128, false);
        }
        {
            FireState fire(2, 2);
            std::vector<EnvironmentalCell> env(4, {1000.0, 1});
            fire.initializeCell(0, 0, CellState::NonBurnable);
            env[0].fuel = 6;
            fire.initializeCell(1, 0, CellState::Burning);
            runCase(fire, env, 30, 20, 10, 40, 128, true);
        }
        {
            FireState fire(2, 3);
            runCase(fire, std::vector<EnvironmentalCell>(6, {1000.0, 1}),
                    30, 30, 30, 3, 128, false);
        }
        for (unsigned block : {128u, 256u, 512u}) {
            constexpr std::size_t rows = 31, cols = 37;
            FireState fire(rows, cols);
            std::vector<EnvironmentalCell> env(rows * cols);
            for (std::size_t r = 0; r < rows; ++r) {
                for (std::size_t c = 0; c < cols; ++c) {
                    const auto i = r * cols + c;
                    env[i] = {1000.0 + 2.0 * r + 3.0 * c,
                              static_cast<std::uint8_t>(1 + i % 5)};
                    if (c == 18 && r != 15) {
                        env[i].fuel = 6;
                        fire.initializeCell(r, c, CellState::NonBurnable);
                    }
                    if (r == 0 || c == 0) {
                        env[i].fuel = 0;
                        fire.initializeCell(r, c, CellState::Excluded);
                    }
                }
            }
            fire.initializeCell(5, 5, CellState::Burning);
            fire.initializeCell(15, 16, CellState::Burning);
            fire.initializeCell(25, 30, CellState::Burning);
            runCase(fire, env, 30, 30, 15, 120, block, true);
        }
        std::cout << "Exact discrete comparisons: " << discrete << "\n"
                  << "Progress comparisons: " << floating << "\n"
                  << "Maximum progress error: " << max_error << "\n"
                  << "ALL CUDA EQUIVALENCE TESTS PASSED\n";
        return 0;
    } catch (const std::exception& e) {
        std::cerr << "ERROR: " << e.what() << "\n";
        return 1;
    }
}
