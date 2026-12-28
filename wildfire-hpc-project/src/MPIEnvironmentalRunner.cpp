#include "MPIEnvironmentalRunner.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <exception>
#include <limits>
#include <stdexcept>
#include <utility>

namespace wildfire {

namespace {

constexpr std::size_t directions = 8;

constexpr std::array<int, directions> dr = {
    -1, 0, 1, 0,
    -1, 1, 1, -1
};

constexpr std::array<int, directions> dc = {
    0, 1, 0, -1,
    1, 1, -1, -1
};

void require(bool condition, const char* message) {

    if (!condition) {
        throw std::invalid_argument(message);
    }
}

void checkMPI(int result) {

    if (result != MPI_SUCCESS) {
        throw std::runtime_error("MPI operation failed");
    }
}

bool traversable(CellState state) {

    return state == CellState::Unburned
        || state == CellState::Burning
        || state == CellState::Burned;
}

// All ranks must reject a failed staged operation
// before any rank commits its simulation updates.

void collectiveCheck(
    const std::exception_ptr& error,
    MPI_Comm communicator
) {

    const int local_failed = error ? 1 : 0;

    int global_failed = 0;

    checkMPI(
        MPI_Allreduce(
            &local_failed,
            &global_failed,
            1,
            MPI_INT,
            MPI_MAX,
            communicator
        )
    );

    if (global_failed != 0) {

        if (error) {
            std::rethrow_exception(error);
        }

        throw std::invalid_argument(
            "Environmental operation rejected by another rank"
        );
    }
}

} // namespace

MPIEnvironmentalRunner::MPIEnvironmentalRunner(
    RowPartition partition,
    double pixel_width,
    double pixel_height,
    double timestep_seconds,
    std::vector<EnvironmentalCell> environment,
    SpreadParameters parameters,
    MPI_Comm communicator
)
    : partition_(partition),
      communicator_(communicator),
      exchange_(partition, communicator),
      pixel_width_(pixel_width),
      pixel_height_(pixel_height),
      timestep_seconds_(timestep_seconds),
      environment_(std::move(environment)),
      spread_(parameters)
{

    std::exception_ptr error;

    std::vector<std::uint8_t> fuels;
    std::vector<double> elevations;

    try {

        require(
            partition_.global_rows <=
                std::numeric_limits<std::uint32_t>::max()
                / partition_.columns,
            "Global weather index range exceeded"
        );

        require(
            environment_.size() == partition_.localCells(),
            "Incorrect local environment size"
        );

        require(
            std::isfinite(pixel_width_) &&
            pixel_width_ > 0.0 &&
            std::isfinite(pixel_height_) &&
            pixel_height_ > 0.0 &&
            std::isfinite(timestep_seconds_) &&
            timestep_seconds_ > 0.0,
            "Invalid physical dimensions or timestep"
        );

        require(
            environment_.size() <=
                std::numeric_limits<std::size_t>::max()
                / directions,
            "Local progress storage overflow"
        );

        fuels.reserve(environment_.size());
        elevations.reserve(environment_.size());

        for (const auto& cell : environment_) {

            const double factor =
                EnvironmentalSpread::fuelFactor(cell.fuel);

            if (factor > 0.0) {

                require(
                    std::isfinite(cell.elevation_m),
                    "Invalid burnable elevation"
                );
            }

            fuels.push_back(cell.fuel);
            elevations.push_back(cell.elevation_m);
        }

        progress_.assign(
            environment_.size() * directions,
            0.0
        );

    } catch (...) {

        error = std::current_exception();
    }

    collectiveCheck(error, communicator_);

    // Static environmental properties are exchanged
    // once and remain immutable during propagation.

    fuel_halos_ = exchange_.exchange(
        fuels,
        std::uint8_t{0}
    );

    elevation_halos_ = exchange_.exchange(
        elevations,
        0.0
    );
}

const RowPartition&
MPIEnvironmentalRunner::partition() const noexcept {

    return partition_;
}

double MPIEnvironmentalRunner::timestepSeconds()
    const noexcept {

    return timestep_seconds_;
}

double MPIEnvironmentalRunner::elapsedSeconds()
    const noexcept {

    return static_cast<double>(completed_steps_)
        * timestep_seconds_;
}

double MPIEnvironmentalRunner::progressAt(
    std::size_t local_target,
    std::size_t direction
) const {

    require(
        local_target < environment_.size() &&
        direction < directions,
        "Invalid local progress index"
    );

    return progress_.at(
        local_target * directions + direction
    );
}

EnvironmentalStepResult MPIEnvironmentalRunner::step(
    FireState& local_fire,
    const WeatherProvider& weather
) {

    const auto& grid = local_fire.current();

    const auto rows = partition_.local_rows;
    const auto cols = partition_.columns;

    const auto signed_rows =
        static_cast<std::ptrdiff_t>(rows);

    const auto signed_cols =
        static_cast<std::ptrdiff_t>(cols);

    std::vector<std::uint8_t> owned_states;

    std::exception_ptr error;

    // Phase 1: Validate local state and prepare messages.

    try {

        require(
            static_cast<bool>(weather),
            "Missing weather provider"
        );

        require(
            grid.rows() == rows &&
            grid.cols() == cols &&
            local_fire.timestep() == completed_steps_,
            "Local fire state and runner mismatch"
        );

        require(
            completed_steps_ <
                static_cast<std::size_t>(
                    std::numeric_limits<ArrivalTime>::max()
                ),
            "Arrival timestep overflow"
        );

        require(
            std::isfinite(
                (static_cast<double>(completed_steps_) + 1.0)
                    * timestep_seconds_
            ),
            "Physical simulation time overflow"
        );

        owned_states.resize(partition_.localCells());

        for (std::size_t r = 0; r < rows; ++r) {

            for (std::size_t c = 0; c < cols; ++c) {

                const auto index = r * cols + c;

                const auto state = grid.at(r, c);

                const double factor =
                    EnvironmentalSpread::fuelFactor(
                        environment_[index].fuel
                    );

                if (traversable(state)) {

                    require(
                        factor > 0.0,
                        "Burnable state has non-burnable fuel"
                    );
                }

                if (state == CellState::NonBurnable) {

                    require(
                        factor == 0.0,
                        "Non-burnable state has burnable fuel"
                    );
                }

                owned_states[index] =
                    static_cast<std::uint8_t>(state);
            }
        }

    } catch (...) {

        error = std::current_exception();
    }

    collectiveCheck(error, communicator_);

    // Phase 2: Exchange current-state boundaries.

    const auto state_halos = exchange_.exchange(
        owned_states,
        static_cast<std::uint8_t>(CellState::Excluded)
    );

    // Local coordinate rows -1 and local_rows refer
    // to neighbouring halos, when they exist.

    const auto inDomain =
        [&](std::ptrdiff_t r, std::ptrdiff_t c) {

        if (c < 0 || c >= signed_cols) {
            return false;
        }

        if (r == -1) {
            return partition_.hasUpperNeighbour();
        }

        if (r == signed_rows) {
            return partition_.hasLowerNeighbour();
        }

        return r >= 0 && r < signed_rows;
    };

    const auto stateAt =
        [&](std::ptrdiff_t r, std::ptrdiff_t c) {

        const auto col = static_cast<std::size_t>(c);

        if (r == -1) {

            return static_cast<CellState>(
                state_halos.upper[col]
            );
        }

        if (r == signed_rows) {

            return static_cast<CellState>(
                state_halos.lower[col]
            );
        }

        return grid.at(r, c);
    };

    const auto environmentAt =
        [&](std::ptrdiff_t r,
            std::ptrdiff_t c) -> EnvironmentalCell {

        const auto col = static_cast<std::size_t>(c);

        if (r == -1) {

            return {
                elevation_halos_.upper[col],
                fuel_halos_.upper[col]
            };
        }

        if (r == signed_rows) {

            return {
                elevation_halos_.lower[col],
                fuel_halos_.lower[col]
            };
        }

        return environment_[
            static_cast<std::size_t>(r) * cols + col
        ];
    };

    // Phase 3: Stage owned target updates.

    struct Pending {

        std::size_t target;

        std::array<double, directions> progress;

        bool ignite;
    };

    std::vector<Pending> pending;

    std::uint64_t local_new = 0;

    error = nullptr;

    try {

        for (std::size_t r = 0; r < rows; ++r) {

            for (std::size_t c = 0; c < cols; ++c) {

                const auto row =
                    static_cast<std::ptrdiff_t>(r);

                const auto col =
                    static_cast<std::ptrdiff_t>(c);

                if (grid.at(row, col) != CellState::Unburned) {

                    continue;
                }

                bool adjacent_fire = false;

                for (std::size_t d = 0; d < directions; ++d) {

                    const auto sr = row - dr[d];
                    const auto sc = col - dc[d];

                    if (
                        inDomain(sr, sc) &&
                        stateAt(sr, sc) == CellState::Burning
                    ) {

                        adjacent_fire = true;
                        break;
                    }
                }

                if (!adjacent_fire) {
                    continue;
                }

                const auto target = r * cols + c;

                const auto global_target =
                    partition_.globalRow(r) * cols + c;

                // ERA5 mapping always uses global indices.

                const auto local_weather = weather(
                    static_cast<std::uint32_t>(global_target)
                );

                require(
                    std::isfinite(local_weather.east_grid) &&
                    std::isfinite(local_weather.north_grid) &&
                    std::isfinite(local_weather.relative_humidity) &&
                    local_weather.relative_humidity >= 0.0 &&
                    local_weather.relative_humidity <= 100.0,
                    "Invalid target weather"
                );

                Pending update{};

                update.target = target;

                std::copy_n(
                    progress_.begin() + target * directions,
                    directions,
                    update.progress.begin()
                );

                for (std::size_t d = 0; d < directions; ++d) {

                    const auto sr = row - dr[d];
                    const auto sc = col - dc[d];

                    if (!inDomain(sr, sc)) {

                        continue;
                    }

                    if (stateAt(sr, sc) != CellState::Burning) {

                        continue;
                    }

                    bool corner_clear = true;

                    if (dr[d] != 0 && dc[d] != 0) {

                        corner_clear =
                            traversable(stateAt(sr, col)) &&
                            traversable(stateAt(row, sc));
                    }

                    const auto source =
                        environmentAt(sr, sc);

                    const auto& target_environment =
                        environment_[target];

                    const SpreadEdge edge{

                        dr[d],
                        dc[d],

                        pixel_width_,
                        pixel_height_,

                        source.elevation_m,
                        target_environment.elevation_m,

                        source.fuel,
                        target_environment.fuel,

                        true,
                        true,

                        corner_clear
                    };

                    // Reuse the original physical equations.

                    const auto result = spread_.evaluate(
                        edge,
                        local_weather
                    );

                    if (!result.eligible) {

                        // Preserve previously accumulated
                        // progress on paused diagonal edges.

                        continue;
                    }

                    require(
                        std::isfinite(result.rate_ms) &&
                        result.rate_ms > 0.0 &&
                        std::isfinite(result.distance_m) &&
                        result.distance_m > 0.0,
                        "Invalid directional spread result"
                    );

                    update.progress[d] = std::min(

                        result.distance_m,

                        update.progress[d] +
                            result.rate_ms * timestep_seconds_
                    );

                    if (
                        update.progress[d] + 1e-9
                            >= result.distance_m
                    ) {

                        update.ignite = true;
                    }
                }

                if (update.ignite) {

                    ++local_new;
                }

                pending.push_back(update);
            }
        }

    } catch (...) {

        error = std::current_exception();
    }

    // No rank commits if any rank rejects the step.

    collectiveCheck(error, communicator_);

    // Phase 4: Compute global ignition count.

    std::uint64_t global_new = 0;

    checkMPI(
        MPI_Allreduce(
            &local_new,
            &global_new,
            1,
            MPI_UINT64_T,
            MPI_SUM,
            communicator_
        )
    );

    // Phase 5: Commit owned cells synchronously.

    for (std::size_t r = 0; r < rows; ++r) {

        for (std::size_t c = 0; c < cols; ++c) {

            local_fire.setNext(
                r, c,
                grid.at(r, c)
            );
        }
    }

    for (const auto& update : pending) {

        std::copy(
            update.progress.begin(),
            update.progress.end(),
            progress_.begin()
                + update.target * directions
        );

        if (update.ignite) {

            local_fire.setNext(
                update.target / cols,
                update.target % cols,
                CellState::Burning
            );
        }
    }

    local_fire.advance(false);

    ++completed_steps_;

    return {

        completed_steps_,

        elapsedSeconds(),

        static_cast<std::size_t>(global_new)
    };
}

} // namespace wildfire
