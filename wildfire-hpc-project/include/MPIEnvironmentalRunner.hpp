#pragma once

#include "EnvironmentalRunner.hpp"
#include "DomainDecomposition.hpp"
#include "HaloExchange.hpp"

#include <mpi.h>

namespace wildfire {

class MPIEnvironmentalRunner {

public:

    using WeatherProvider =
        EnvironmentalRunner::WeatherProvider;

    MPIEnvironmentalRunner(
        RowPartition partition,
        double pixel_width,
        double pixel_height,
        double timestep_seconds,
        std::vector<EnvironmentalCell> environment,
        SpreadParameters parameters,
        MPI_Comm communicator
    );

    EnvironmentalStepResult step(
        FireState& local_fire,
        const WeatherProvider& weather
    );

    const RowPartition& partition() const noexcept;

    double timestepSeconds() const noexcept;

    double elapsedSeconds() const noexcept;

    double progressAt(
        std::size_t local_target,
        std::size_t direction
    ) const;

private:

    RowPartition partition_;

    MPI_Comm communicator_;

    HaloExchange exchange_;

    double pixel_width_;
    double pixel_height_;
    double timestep_seconds_;

    std::size_t completed_steps_ = 0;

    std::vector<EnvironmentalCell> environment_;

    EnvironmentalSpread spread_;

    HaloRows<std::uint8_t> fuel_halos_;
    HaloRows<double> elevation_halos_;

    std::vector<double> progress_;
};

} // namespace wildfire
