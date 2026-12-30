#include "CUDAEnvironmentalRunner.hpp"

#include <cuda_runtime.h>

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <limits>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

namespace wildfire {
namespace {

constexpr unsigned directions = 8;
constexpr double pi = 3.14159265358979323846;

void require(bool condition, const char* message) {
    if (!condition) throw std::invalid_argument(message);
}

void cudaCheck(cudaError_t status, const char* operation) {
    if (status != cudaSuccess) {
        throw std::runtime_error(
            std::string(operation) + ": " + cudaGetErrorString(status));
    }
}

template<class T>
class DeviceBuffer {
public:
    DeviceBuffer() = default;
    ~DeviceBuffer() { if (data_) cudaFree(data_); }
    DeviceBuffer(const DeviceBuffer&) = delete;
    DeviceBuffer& operator=(const DeviceBuffer&) = delete;

    void reserve(std::size_t size) {
        if (size <= capacity_) return;
        require(size <= std::numeric_limits<std::size_t>::max() / sizeof(T),
                "CUDA allocation size overflow");
        T* replacement = nullptr;
        cudaCheck(cudaMalloc(reinterpret_cast<void**>(&replacement),
                             size * sizeof(T)), "cudaMalloc");
        if (data_) {
            const auto status = cudaFree(data_);
            if (status != cudaSuccess) {
                cudaFree(replacement);
                cudaCheck(status, "cudaFree");
            }
        }
        data_ = replacement;
        capacity_ = size;
    }

    T* get() const { return data_; }

    void upload(const T* source, std::size_t size) {
        if (!size) return;
        reserve(size);
        cudaCheck(cudaMemcpy(data_, source, size * sizeof(T),
                             cudaMemcpyHostToDevice), "host-to-device copy");
    }

    void download(T* destination, std::size_t size) const {
        if (!size) return;
        require(size <= capacity_, "CUDA download exceeds allocation");
        cudaCheck(cudaMemcpy(destination, data_, size * sizeof(T),
                             cudaMemcpyDeviceToHost), "device-to-host copy");
    }

    void zero(std::size_t size) {
        if (!size) return;
        reserve(size);
        cudaCheck(cudaMemset(data_, 0, size * sizeof(T)), "cudaMemset");
    }

private:
    T* data_ = nullptr;
    std::size_t capacity_ = 0;
};

struct Candidate {
    std::uint32_t target;
    double east;
    double north;
    double humidity;
};

struct Pending {
    double progress[directions];
    bool ignite;
};

__device__ __constant__ int row_offsets[directions] =
    {-1, 0, 1, 0, -1, 1, 1, -1};
__device__ __constant__ int col_offsets[directions] =
    {0, 1, 0, -1, 1, 1, -1, -1};

__device__ bool traversable(CellState s) {
    return s == CellState::Unburned || s == CellState::Burning
        || s == CellState::Burned;
}

__device__ double fuelFactor(std::uint8_t fuel) {
    switch (fuel) {
        case 0: case 6: case 7: return 0.0;
        case 1: return 1.0;
        case 2: return 1.2;
        case 3: return 1.1;
        case 4: return 0.6;
        case 5: return 0.2;
        case 8: return 0.3;
        case 9: return 0.8;
        case 10: return 0.4;
        default: return -1.0; // Host validates all fuel classes.
    }
}

__device__ bool inBounds(long long row, long long col,
                         std::size_t rows, std::size_t cols) {
    return row >= 0 && col >= 0
        && static_cast<std::size_t>(row) < rows
        && static_cast<std::size_t>(col) < cols;
}

__device__ std::size_t indexOf(long long row, long long col,
                               std::size_t cols) {
    return static_cast<std::size_t>(row) * cols
        + static_cast<std::size_t>(col);
}

// Match std::clamp and std::min comparison ordering, not a new model.
__device__ double safeExp(double x) {
    const double low = x < -10.0 ? -10.0 : x;
    return exp(10.0 < low ? 10.0 : low);
}

__device__ double minimum(double a, double b) {
    return b < a ? b : a;
}

__global__ void discover(const CellState* states,
                         const EnvironmentalCell* environment,
                         std::size_t rows, std::size_t cols,
                         std::uint32_t* ids, unsigned* count,
                         unsigned* error) {
    const std::size_t t = static_cast<std::size_t>(blockIdx.x)
                        * blockDim.x + threadIdx.x;
    if (t >= rows * cols) return;

    const CellState state = states[t];
    const double factor = fuelFactor(environment[t].fuel);
    if ((traversable(state) && !(factor > 0.0))
        || (state == CellState::NonBurnable && factor != 0.0)) {
        atomicExch(error, 1u);
        return;
    }
    if (state != CellState::Unburned) return;

    const auto row = static_cast<long long>(t / cols);
    const auto col = static_cast<long long>(t % cols);
    for (unsigned d = 0; d < directions; ++d) {
        const auto sr = row - row_offsets[d];
        const auto sc = col - col_offsets[d];
        if (inBounds(sr, sc, rows, cols)
            && states[indexOf(sr, sc, cols)] == CellState::Burning) {
            const unsigned position = atomicAdd(count, 1u);
            ids[position] = static_cast<std::uint32_t>(t);
            return;
        }
    }
}

__global__ void evaluate(const CellState* states,
                         const EnvironmentalCell* environment,
                         const double* progress,
                         const Candidate* candidates, std::size_t count,
                         std::size_t rows, std::size_t cols,
                         double width, double height, double dt,
                         SpreadParameters p, Pending* pending,
                         unsigned* error) {
    const std::size_t i = static_cast<std::size_t>(blockIdx.x)
                        * blockDim.x + threadIdx.x;
    if (i >= count) return;

    const Candidate c = candidates[i];
    const std::size_t t = c.target;
    const auto row = static_cast<long long>(t / cols);
    const auto col = static_cast<long long>(t % cols);

    Pending update{};
    for (unsigned d = 0; d < directions; ++d) {
        update.progress[d] = progress[t * directions + d];
    }

    for (unsigned d = 0; d < directions; ++d) {
        const int dr = row_offsets[d];
        const int dc = col_offsets[d];
        const auto sr = row - dr;
        const auto sc = col - dc;
        if (!inBounds(sr, sc, rows, cols)) continue;
        const std::size_t source = indexOf(sr, sc, cols);
        if (states[source] != CellState::Burning) continue;

        const double east = dc * width;
        const double north = -dr * height;
        const double distance = hypot(east, north);
        const double unit_east = east / distance;
        const double unit_north = north / distance;
        const double wind_along = c.east * unit_east + c.north * unit_north;
        const double gradient = (environment[t].elevation_m
                                - environment[source].elevation_m) / distance;

        if (dr != 0 && dc != 0) {
            if (!traversable(states[indexOf(sr, col, cols)])
                || !traversable(states[indexOf(row, sc, cols)])) continue;
            const double wind_speed = hypot(c.east, c.north);
            if (wind_speed < p.diagonal_minimum_wind) continue;
            const double alignment = wind_along / wind_speed;
            const double minimum_alignment =
                cos(p.diagonal_maximum_angle * pi / 180.0);
            if (wind_along <= 0.0
                || alignment + 1e-12 < minimum_alignment) continue;
        }

        const double source_factor = fuelFactor(environment[source].fuel);
        const double target_factor = fuelFactor(environment[t].fuel);
        if (source_factor == 0.0 || target_factor == 0.0) continue;

        const double wind_factor = safeExp(p.wind_coefficient * wind_along);
        const double slope_factor = safeExp(p.slope_coefficient * gradient);
        const double humidity_factor = safeExp(
            p.humidity_coefficient * (p.reference_humidity - c.humidity)
            / 100.0);
        const double raw_rate = p.reference_rate * target_factor
                              * wind_factor * slope_factor * humidity_factor;
        const double rate = minimum(p.maximum_rate, raw_rate);

        if (!isfinite(rate) || !(rate > 0.0)
            || !isfinite(distance) || !(distance > 0.0)) {
            atomicExch(error, 2u);
            return;
        }

        update.progress[d] = minimum(
            distance, update.progress[d] + rate * dt);
        if (update.progress[d] + 1e-9 >= distance) update.ignite = true;
    }

    pending[i] = update;
}

__global__ void commit(const Candidate* candidates, const Pending* pending,
                       std::size_t count, CellState* next,
                       ArrivalTime* arrivals, double* progress,
                       ArrivalTime step, unsigned* newly) {
    const std::size_t i = static_cast<std::size_t>(blockIdx.x)
                        * blockDim.x + threadIdx.x;
    if (i >= count) return;
    const std::size_t t = candidates[i].target;
    const Pending update = pending[i];

    for (unsigned d = 0; d < directions; ++d) {
        progress[t * directions + d] = update.progress[d];
    }
    if (update.ignite) {
        next[t] = CellState::Burning;
        if (arrivals[t] == FireState::Unreached) arrivals[t] = step;
        atomicAdd(newly, 1u);
    }
}

} // namespace

struct CUDAEnvironmentalRunner::Impl {
    std::size_t rows, cols, n;
    double width, height, dt;
    SpreadParameters parameters;
    unsigned threads;
    std::size_t completed = 0;
    bool usable = true;

    DeviceBuffer<CellState> states_a, states_b;
    CellState* current = nullptr;
    CellState* next = nullptr;
    DeviceBuffer<ArrivalTime> arrivals;
    DeviceBuffer<EnvironmentalCell> environment;
    DeviceBuffer<double> progress;
    DeviceBuffer<std::uint32_t> ids;
    DeviceBuffer<unsigned> counters; // candidate count, error, newly ignited
    DeviceBuffer<Candidate> candidates;
    DeviceBuffer<Pending> pending;
    std::vector<std::uint32_t> host_ids;
    std::vector<Candidate> host_candidates;

    Impl(const FireState& initial, double w, double h, double step,
         const std::vector<EnvironmentalCell>& env, SpreadParameters p,
         unsigned block)
        : rows(initial.current().rows()), cols(initial.current().cols()),
          n(initial.current().size()), width(w), height(h), dt(step),
          parameters(p), threads(block) {
        // Reuse the existing CPU parameter and fuel validation functions.
        const EnvironmentalSpread validated(p);
        (void)validated;
        require(initial.timestep() == 0, "CUDA initial timestep must be zero");
        require(rows > 0 && cols > 0 && n > 0
                && n <= std::numeric_limits<std::uint32_t>::max(),
                "CUDA grid exceeds cell index range");
        require(n <= std::numeric_limits<std::size_t>::max() / directions,
                "CUDA progress size overflow");
        require(env.size() == n, "Environmental cell count mismatch");
        require(std::isfinite(w) && w > 0.0 && std::isfinite(h) && h > 0.0,
                "Invalid environmental pixel dimensions");
        require(std::isfinite(dt) && dt > 0.0, "Invalid physical timestep");
        require(block > 0, "Invalid CUDA block size");

        std::vector<CellState> host_states(n);
        std::vector<ArrivalTime> host_arrivals(n);
        for (std::size_t i = 0; i < n; ++i) {
            if (EnvironmentalSpread::fuelFactor(env[i].fuel) > 0.0) {
                require(std::isfinite(env[i].elevation_m),
                        "Invalid burnable cell elevation");
            }
            host_states[i] = initial.current().at(i / cols, i % cols);
            host_arrivals[i] = initial.arrivalAt(i / cols, i % cols);
        }

        int device = 0;
        cudaCheck(cudaGetDevice(&device), "cudaGetDevice");
        cudaDeviceProp prop{};
        cudaCheck(cudaGetDeviceProperties(&prop, device), "cudaGetDeviceProperties");
        require(threads <= static_cast<unsigned>(prop.maxThreadsPerBlock)
                && threads <= static_cast<unsigned>(prop.maxThreadsDim[0]),
                "CUDA block size exceeds device limit");
        require((n - 1) / threads + 1
                    <= static_cast<std::size_t>(prop.maxGridSize[0]),
                "CUDA grid exceeds launch limit");

        states_a.upload(host_states.data(), n);
        states_b.upload(host_states.data(), n);
        current = states_a.get();
        next = states_b.get();
        arrivals.upload(host_arrivals.data(), n);
        environment.upload(env.data(), n);
        progress.zero(n * directions);
        ids.reserve(n);
        counters.reserve(3);
        cudaCheck(cudaDeviceSynchronize(), "CUDA initialization");
    }

    unsigned blocks(std::size_t count) const {
        return static_cast<unsigned>((count - 1) / threads + 1);
    }

    EnvironmentalStepResult advance(
        const EnvironmentalRunner::WeatherProvider& weather) {
        require(usable, "CUDA runner unusable after failed device commit");
        require(static_cast<bool>(weather), "Missing environmental weather provider");
        require(completed < static_cast<std::size_t>(
                    std::numeric_limits<ArrivalTime>::max()),
                "Physical arrival timestep overflow");
        require(std::isfinite((static_cast<double>(completed) + 1.0) * dt),
                "Physical simulation time overflow");

        counters.zero(3);
        discover<<<blocks(n), threads>>>(current, environment.get(),
            rows, cols, ids.get(), counters.get(), counters.get() + 1);
        cudaCheck(cudaGetLastError(), "CUDA candidate discovery launch");
        unsigned result[3]{};
        counters.download(result, 3); // Also checks completion of discovery.
        require(result[1] == 0, "Invalid fire-state/fuel relationship");
        const std::size_t count = result[0];
        require(count <= n, "Invalid CUDA candidate count");

        // Preserve deterministic row-major weather-provider invocation.
        // A rejected provider cannot modify device propagation or state.
        host_ids.resize(count);
        ids.download(host_ids.data(), count);
        std::sort(host_ids.begin(), host_ids.end());
        host_candidates.clear();
        host_candidates.reserve(count);
        for (const auto target : host_ids) {
            const auto local = weather(target);
            require(std::isfinite(local.east_grid)
                    && std::isfinite(local.north_grid)
                    && std::isfinite(local.relative_humidity)
                    && local.relative_humidity >= 0.0
                    && local.relative_humidity <= 100.0,
                    "Invalid target weather");
            host_candidates.push_back({target, local.east_grid,
                                       local.north_grid, local.relative_humidity});
        }

        if (count) {
            candidates.upload(host_candidates.data(), count);
            pending.reserve(count);
            evaluate<<<blocks(count), threads>>>(current, environment.get(),
                progress.get(), candidates.get(), count, rows, cols,
                width, height, dt, parameters, pending.get(), counters.get() + 1);
            cudaCheck(cudaGetLastError(), "CUDA directional evaluation launch");
            counters.download(result, 3);
            require(result[1] == 0, "Invalid directional spread result");
        }

        // All model-input and numerical errors are checked before committing.
        // A hardware/runtime error during commit is fatal to this runner.
        try {
            cudaCheck(cudaMemcpy(next, current, n * sizeof(CellState),
                                 cudaMemcpyDeviceToDevice), "CUDA copy next state");
            if (count) {
                commit<<<blocks(count), threads>>>(candidates.get(), pending.get(),
                    count, next, arrivals.get(), progress.get(),
                    static_cast<ArrivalTime>(completed + 1), counters.get() + 2);
                cudaCheck(cudaGetLastError(), "CUDA commit launch");
                counters.download(result, 3);
            } else {
                cudaCheck(cudaDeviceSynchronize(), "CUDA empty step");
            }
            std::swap(current, next);
            ++completed;
        } catch (...) {
            usable = false;
            throw;
        }

        return {completed, static_cast<double>(completed) * dt, result[2]};
    }
};

CUDAEnvironmentalRunner::CUDAEnvironmentalRunner(
    const FireState& initial, double width, double height, double dt,
    const std::vector<EnvironmentalCell>& env, SpreadParameters p,
    unsigned threads)
    : impl_(std::make_unique<Impl>(initial, width, height, dt, env, p, threads)) {}

CUDAEnvironmentalRunner::~CUDAEnvironmentalRunner() = default;

EnvironmentalStepResult CUDAEnvironmentalRunner::step(
    const EnvironmentalRunner::WeatherProvider& weather) {
    return impl_->advance(weather);
}

CUDAEnvironmentalRunner::Snapshot
CUDAEnvironmentalRunner::download(bool include_progress) const {
    require(impl_->usable, "CUDA runner unusable after failed device commit");
    Snapshot result;
    result.states.resize(impl_->n);
    result.arrivals.resize(impl_->n);
    cudaCheck(cudaMemcpy(result.states.data(), impl_->current,
                         impl_->n * sizeof(CellState), cudaMemcpyDeviceToHost),
              "CUDA final state download");
    impl_->arrivals.download(result.arrivals.data(), impl_->n);
    if (include_progress) {
        result.progress.resize(impl_->n * directions);
        impl_->progress.download(result.progress.data(), result.progress.size());
    }
    return result;
}

double CUDAEnvironmentalRunner::elapsedSeconds() const noexcept {
    return static_cast<double>(impl_->completed) * impl_->dt;
}

} // namespace wildfire
