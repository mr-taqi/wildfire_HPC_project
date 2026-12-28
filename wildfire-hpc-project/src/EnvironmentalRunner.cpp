#include "EnvironmentalRunner.hpp"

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

// Direction from source to target.
constexpr std::array<int, directions> dr = {
    -1, 0, 1, 0,
    -1, 1, 1, -1
};

constexpr std::array<int, directions> dc = {
    0, 1, 0, -1,
    1, 1, -1, -1
};

void require(
    bool condition,
    const char* message
) {
    if (!condition) {
        throw std::invalid_argument(message);
    }
}

bool traversable(CellState state) {

    return state == CellState::Unburned
        || state == CellState::Burning
        || state == CellState::Burned;
}

} // namespace

EnvironmentalRunner::EnvironmentalRunner(
    std::size_t rows,
    std::size_t cols,
    double pixel_width,
    double pixel_height,
    double timestep_seconds,
    std::vector<EnvironmentalCell> environment,
    SpreadParameters parameters
)
    : rows_(rows),
      cols_(cols),
      pixel_width_(pixel_width),
      pixel_height_(pixel_height),
      timestep_seconds_(timestep_seconds),
      environment_(std::move(environment)),
      spread_(parameters) {

    require(
        rows_ > 0 && cols_ > 0,
        "Invalid environmental grid dimensions"
    );

    require(
        rows_ <=
            std::numeric_limits<std::size_t>::max()
                / cols_,
        "Environmental grid size overflow"
    );

    const auto count = rows_ * cols_;

    require(
        count <=
            std::numeric_limits<std::uint32_t>::max(),
        "Environmental grid exceeds cell index range"
    );

    require(
        environment_.size() == count,
        "Environmental cell count mismatch"
    );

    require(
        std::isfinite(pixel_width_)
        && pixel_width_ > 0.0
        && std::isfinite(pixel_height_)
        && pixel_height_ > 0.0,
        "Invalid environmental pixel dimensions"
    );

    require(
        std::isfinite(timestep_seconds_)
        && timestep_seconds_ > 0.0,
        "Invalid physical timestep"
    );

    require(
        count <=
            std::numeric_limits<std::size_t>::max()
                / directions,
        "Propagation progress size overflow"
    );

    for (const auto& cell : environment_) {

        EnvironmentalSpread::fuelFactor(
            cell.fuel
        );

        if (EnvironmentalSpread::fuelFactor(
                cell.fuel) > 0.0) {

            require(
                std::isfinite(cell.elevation_m),
                "Invalid burnable cell elevation"
            );
        }
    }

    progress_.assign(
        count * directions,
        0.0
    );
}

double EnvironmentalRunner::timestepSeconds()
    const noexcept {

    return timestep_seconds_;
}

double EnvironmentalRunner::elapsedSeconds()
    const noexcept {

    return static_cast<double>(completed_steps_)
        * timestep_seconds_;
}

double EnvironmentalRunner::arrivalSeconds(
    const FireState& fire,
    std::ptrdiff_t row,
    std::ptrdiff_t col
) const {

    require(
        fire.current().rows() == rows_
        && fire.current().cols() == cols_
        && fire.timestep() == completed_steps_,
        "Fire state and runner mismatch"
    );

    const auto arrival = fire.arrivalAt(row, col);

    // Preserve existing negative state sentinels.
    if (arrival < 0) {
        return static_cast<double>(arrival);
    }

    return static_cast<double>(arrival)
        * timestep_seconds_;
}

double EnvironmentalRunner::progressAt(
    std::size_t target,
    std::size_t direction
) const {

    require(
        target < environment_.size()
        && direction < directions,
        "Invalid propagation progress index"
    );

    return progress_.at(
        target * directions + direction
    );
}

EnvironmentalStepResult EnvironmentalRunner::step(
    FireState& fire,
    const WeatherProvider& weather,
    bool parallel
) {

#ifndef WILDFIRE_HAS_OPENMP
    require(
        !parallel,
        "OpenMP support is not enabled"
    );
#endif

    require(
        static_cast<bool>(weather),
        "Missing environmental weather provider"
    );

    const auto& grid = fire.current();

    require(
        grid.rows() == rows_
        && grid.cols() == cols_,
        "Fire state and environment dimensions differ"
    );

    require(
        fire.timestep() == completed_steps_,
        "Fire state and runner timestep differ"
    );

    require(
        completed_steps_ <
            static_cast<std::size_t>(
                std::numeric_limits<ArrivalTime>::max()
            ),
        "Physical arrival timestep overflow"
    );

    require(
        std::isfinite(
            (static_cast<double>(completed_steps_) + 1.0)
                * timestep_seconds_
        ),
        "Physical simulation time overflow"
    );

    // Validate environment and weather before
    // modifying the propagation state.
    //
    // The weather provider must be deterministic
    // throughout this step.
    //
    // Store only candidate-target weather.

    struct Candidate {

        std::size_t target;
        LocalWeather weather;
    };


    std::vector<Candidate> candidates;

    // Candidate discovery reads the current grid
    // and immutable environmental properties.
    const auto scan_row =
        [&](std::size_t r, auto&& emit) {


        for (std::size_t c = 0; c < cols_; ++c) {

            const auto row =
                static_cast<std::ptrdiff_t>(r);

            const auto col =
                static_cast<std::ptrdiff_t>(c);

            const auto target = r * cols_ + c;

            const auto state = grid.at(row, col);

            if (traversable(state)) {

                require(
                    EnvironmentalSpread::fuelFactor(
                        environment_[target].fuel
                    ) > 0.0,
                    "Burnable state has non-burnable fuel"
                );
            }

            if (state == CellState::NonBurnable) {

                require(
                    EnvironmentalSpread::fuelFactor(
                        environment_[target].fuel
                    ) == 0.0,
                    "Non-burnable state has burnable fuel"
                );
            }

            if (state != CellState::Unburned) {
                continue;
            }

            bool adjacent_fire = false;

            for (
                std::size_t d = 0;
                d < directions;
                ++d
            ) {

                const auto sr = row - dr[d];
                const auto sc = col - dc[d];

                if (
                    grid.inBounds(sr, sc)
                    && grid.at(sr, sc)
                        == CellState::Burning
                ) {

                    adjacent_fire = true;
                    break;
                }
            }

            if (!adjacent_fire) {
                continue;
            }

            emit(target);
        }
    };

    // Preserve the original weather-provider
    // call order. The provider is not required
    // to support concurrent invocation.
    const auto append_candidate =
        [&](std::size_t target) {

            const auto local = weather(
                static_cast<std::uint32_t>(target)
            );

            require(
                std::isfinite(local.east_grid)
                && std::isfinite(local.north_grid)
                && std::isfinite(local.relative_humidity)
                && local.relative_humidity >= 0.0
                && local.relative_humidity <= 100.0,
                "Invalid target weather"
            );

            candidates.push_back({
                target, local
            });

        };

    if (!parallel) {

        // Original sequential traversal order.
        for (std::size_t r = 0; r < rows_; ++r) {

            scan_row(r, append_candidate);
        }

    } else {

        // Each row owns independent storage.
        std::vector<std::vector<std::size_t>>
            row_targets(rows_);

        std::vector<std::exception_ptr>
            row_errors(rows_);

#ifdef WILDFIRE_HAS_OPENMP
        #pragma omp parallel for schedule(static)
#endif
        for (
            std::ptrdiff_t r = 0;
            r < static_cast<std::ptrdiff_t>(rows_);
            ++r
        ) {

            const auto row =
                static_cast<std::size_t>(r);

            try {

                scan_row(
                    row,
                    [&](std::size_t target) {

                        row_targets[row].push_back(
                            target
                        );
                    }
                );

            } catch (...) {

                row_errors[row] =
                    std::current_exception();
            }
        }

        // Deterministic row-major merge.
        // Weather sampling remains sequential.
        for (std::size_t r = 0; r < rows_; ++r) {

            for (const auto target : row_targets[r]) {

                append_candidate(target);
            }

            if (row_errors[r]) {

                std::rethrow_exception(
                    row_errors[r]
                );
            }
        }
    }

    // Stage candidate updates before committing
    // either fire states or edge progress.

    struct Pending {

        std::size_t target;

        std::array<double, directions> progress;

        bool ignite;
    };

    std::vector<Pending> pending(
        candidates.size()
    );

    std::vector<std::exception_ptr> errors(
        candidates.size()
    );

    std::size_t newly_ignited = 0;

#ifdef WILDFIRE_HAS_OPENMP
    #pragma omp parallel for schedule(static) if(parallel) reduction(+:newly_ignited)
#endif
    for (
        std::ptrdiff_t i = 0;
        i < static_cast<std::ptrdiff_t>(
            candidates.size()
        );
        ++i
    ) {

        try {

        const auto& candidate =
            candidates[static_cast<std::size_t>(i)];

        const auto target = candidate.target;

        const auto row =
            static_cast<std::ptrdiff_t>(
                target / cols_
            );

        const auto col =
            static_cast<std::ptrdiff_t>(
                target % cols_
            );

        Pending update{};

        update.target = target;

        std::copy_n(
            progress_.begin()
                + target * directions,
            directions,
            update.progress.begin()
        );

        for (
            std::size_t d = 0;
            d < directions;
            ++d
        ) {

            const auto sr = row - dr[d];
            const auto sc = col - dc[d];

            if (!grid.inBounds(sr, sc)) {
                continue;
            }

            if (
                grid.at(sr, sc)
                    != CellState::Burning
            ) {
                continue;
            }

            const auto source =
                static_cast<std::size_t>(sr)
                    * cols_
                + static_cast<std::size_t>(sc);

            bool corner_clear = true;

            if (dr[d] != 0 && dc[d] != 0) {

                corner_clear =
                    traversable(
                        grid.at(sr, col)
                    )
                    && traversable(
                        grid.at(row, sc)
                    );
            }

            const SpreadEdge edge{

                dr[d],
                dc[d],

                pixel_width_,
                pixel_height_,

                environment_[source].elevation_m,
                environment_[target].elevation_m,

                environment_[source].fuel,
                environment_[target].fuel,

                true,
                true,

                corner_clear
            };

            const auto result = spread_.evaluate(
                edge, candidate.weather
            );

            if (!result.eligible) {

                // Pause progress on temporarily
                // ineligible diagonal edges.
                continue;
            }

            require(
                std::isfinite(result.rate_ms)
                && result.rate_ms > 0.0
                && std::isfinite(result.distance_m)
                && result.distance_m > 0.0,
                "Invalid directional spread result"
            );

            update.progress[d] = std::min(
                result.distance_m,
                update.progress[d]
                    + result.rate_ms
                        * timestep_seconds_
            );

            if (
                update.progress[d] + 1e-9
                    >= result.distance_m
            ) {

                update.ignite = true;
            }
        }

        if (update.ignite) {
            ++newly_ignited;
        }

        pending[static_cast<std::size_t>(i)] =
            update;

        } catch (...) {

            errors[static_cast<std::size_t>(i)] =
                std::current_exception();
        }

    }

    // Reject the complete step before committing
    // any update if a worker encountered an error.
    for (const auto& error : errors) {

        if (error) {
            std::rethrow_exception(error);
        }
    }

    // Preserve every existing fire state.
#ifdef WILDFIRE_HAS_OPENMP
    #pragma omp parallel for schedule(static) if(parallel)
#endif
    for (std::size_t r = 0; r < rows_; ++r) {

        for (std::size_t c = 0; c < cols_; ++c) {

            const auto row =
                static_cast<std::ptrdiff_t>(r);

            const auto col =
                static_cast<std::ptrdiff_t>(c);

            fire.setNext(
                row, col,
                grid.at(row, col)
            );
        }
    }

    // Apply staged updates to the next buffer only.
    for (const auto& update : pending) {

        std::copy(
            update.progress.begin(),
            update.progress.end(),
            progress_.begin()
                + update.target * directions
        );

        if (update.ignite) {

            fire.setNext(
                static_cast<std::ptrdiff_t>(
                    update.target / cols_
                ),
                static_cast<std::ptrdiff_t>(
                    update.target % cols_
                ),
                CellState::Burning
            );
        }
    }

    fire.advance(parallel);

    ++completed_steps_;

    return {
        completed_steps_,
        elapsedSeconds(),
        newly_ignited
    };
}

} // namespace wildfire
