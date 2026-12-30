#pragma once

#include "EnvironmentalRunner.hpp"

#include <memory>
#include <vector>

namespace wildfire {

// Device-resident simulation state. Host samples weather in row-major
// candidate order; the GPU discovers candidates and advances the model.
class CUDAEnvironmentalRunner {
public:
    struct Snapshot {
        std::vector<CellState> states;
        std::vector<ArrivalTime> arrivals;
        std::vector<double> progress; // Optional, target-major, eight edges.
    };

    CUDAEnvironmentalRunner(
        const FireState& initial,
        double pixel_width,
        double pixel_height,
        double timestep_seconds,
        const std::vector<EnvironmentalCell>& environment,
        SpreadParameters parameters,
        unsigned int threads_per_block = 256
    );

    ~CUDAEnvironmentalRunner();
    CUDAEnvironmentalRunner(const CUDAEnvironmentalRunner&) = delete;
    CUDAEnvironmentalRunner& operator=(const CUDAEnvironmentalRunner&) = delete;

    EnvironmentalStepResult step(
        const EnvironmentalRunner::WeatherProvider& weather
    );
    Snapshot download(bool include_progress = false) const;
    double elapsedSeconds() const noexcept;

private:
    struct Impl;
    std::unique_ptr<Impl> impl_;
};

} // namespace wildfire
