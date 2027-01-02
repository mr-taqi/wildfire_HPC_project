#!/usr/bin/env bash

# Direct PARAM CUDA build without a CMake dependency.
# Compile on login02 and execute through Slurm.

set -eo pipefail

if [ "$#" -ne 2 ]; then
    echo "Usage: bash build_cuda.sh <source-root> <build-directory>"
    exit 1
fi

SOURCE="$(cd "$1" && pwd)"
BUILD="$2"

if [ "$(hostname -s)" != "login02" ]; then
    echo "ERROR: Compile on PARAM login02."
    exit 1
fi

if [ -e "$BUILD" ]; then
    echo "ERROR: Build directory already exists: $BUILD"
    exit 1
fi

module load compiler/gcc/12.3
module load cuda/12.3

CXX="$(command -v g++)"
NVCC="$(command -v nvcc)"

CORE=(
    Grid
    FireState
    SpreadModel
    SequentialRunner
    HistoricalIgnition
    WeatherData
    EnvironmentalSpread
    EnvironmentalRunner
    ScenarioConfig
    WeatherPerturbation
)

for name in "${CORE[@]}"; do
    test -f "$SOURCE/src/$name.cpp"
done

test -f "$SOURCE/src/CUDAEnvironmentalRunner.cu"
test -f "$SOURCE/src/cuda_environmental_sim_main.cpp"
test -f "$SOURCE/src/portable_sequential_sim_main.cpp"
test -f "$SOURCE/tests/test_environmental_cuda.cpp"

mkdir -p "$BUILD/objects"

BUILD="$(cd "$BUILD" && pwd)"

{
    echo "========== PARAM CUDA BUILD =========="

    hostname
    date

    "$CXX" --version
    "$NVCC" --version

    echo "Source: $SOURCE"
    echo "Build: $BUILD"

    HOST_FLAGS=(
        -std=c++17
        -O3
        -DNDEBUG
        -Wall
        -Wextra
        -Wpedantic
        -Werror
        -I "$SOURCE/include"
    )

    OBJECTS=()

    for name in "${CORE[@]}"; do

        echo "Compiling CPU core: $name"

        "$CXX" "${HOST_FLAGS[@]}" \
            -c "$SOURCE/src/$name.cpp" \
            -o "$BUILD/objects/$name.o"

        OBJECTS+=("$BUILD/objects/$name.o")

    done

    echo "Compiling CUDA environmental kernels"

    "$NVCC" \
        -std=c++17 \
        -O3 \
        -DNDEBUG \
        -arch=sm_80 \
        -ccbin "$CXX" \
        --fmad=false \
        --prec-div=true \
        --prec-sqrt=true \
        --ftz=false \
        -I "$SOURCE/include" \
        -c "$SOURCE/src/CUDAEnvironmentalRunner.cu" \
        -o "$BUILD/objects/CUDAEnvironmentalRunner.o"

    CUDA_OBJECT="$BUILD/objects/CUDAEnvironmentalRunner.o"

    echo "Compiling CUDA regression tests"

    "$CXX" "${HOST_FLAGS[@]}" \
        -c "$SOURCE/tests/test_environmental_cuda.cpp" \
        -o "$BUILD/objects/test_environmental_cuda.o"

    echo "Compiling historical CUDA application"

    "$CXX" "${HOST_FLAGS[@]}" \
        -c "$SOURCE/src/cuda_environmental_sim_main.cpp" \
        -o "$BUILD/objects/cuda_environmental_sim_main.o"

    echo "Linking CUDA regression executable"

    "$NVCC" \
        -arch=sm_80 \
        -ccbin "$CXX" \
        "${OBJECTS[@]}" \
        "$CUDA_OBJECT" \
        "$BUILD/objects/test_environmental_cuda.o" \
        -o "$BUILD/test_environmental_cuda"

    echo "Linking historical CUDA executable"

    "$NVCC" \
        -arch=sm_80 \
        -ccbin "$CXX" \
        "${OBJECTS[@]}" \
        "$CUDA_OBJECT" \
        "$BUILD/objects/cuda_environmental_sim_main.o" \
        -o "$BUILD/wildfire_cuda_environmental_sim"

    echo "Building portable sequential reference"

    "$CXX" "${HOST_FLAGS[@]}" \
        "$SOURCE/src/portable_sequential_sim_main.cpp" \
        "${OBJECTS[@]}" \
        -o "$BUILD/wildfire_portable_sequential_sim"

    (
        cd "$BUILD"

        sha256sum \
            test_environmental_cuda \
            wildfire_cuda_environmental_sim \
            wildfire_portable_sequential_sim \
            > SHA256SUMS

        sha256sum -c SHA256SUMS
    )

    echo "PARAM CUDA BUILD PASSED"

} 2>&1 | tee "$BUILD/build.log"
