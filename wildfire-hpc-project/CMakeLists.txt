cmake_minimum_required(VERSION 3.16)

project(
    WildfireHPC
    VERSION 0.1.0
    LANGUAGES CXX
)

# --------------------------------------------------
# C++ language configuration
# --------------------------------------------------

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

# Default to Debug for single-configuration generators.
if(NOT CMAKE_BUILD_TYPE AND NOT CMAKE_CONFIGURATION_TYPES)
    set(CMAKE_BUILD_TYPE Debug CACHE STRING
        "Build configuration" FORCE)
endif()

# --------------------------------------------------
# Compiler warning policy
# --------------------------------------------------

function(enable_project_warnings target)
    if(CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
        target_compile_options(${target} PRIVATE
            -Wall
            -Wextra
            -Wpedantic
            -Werror
        )
    endif()
endfunction()

# --------------------------------------------------
# Core simulation library
# --------------------------------------------------

add_library(wildfire_core STATIC
    src/Grid.cpp
    src/FireState.cpp
    src/SpreadModel.cpp
    src/SequentialRunner.cpp
)

target_include_directories(wildfire_core PUBLIC
    ${PROJECT_SOURCE_DIR}/include
)

enable_project_warnings(wildfire_core)

# --------------------------------------------------
# Standalone simulation executable
# --------------------------------------------------

add_executable(wildfire_sim
    src/main.cpp
)

target_link_libraries(wildfire_sim PRIVATE
    wildfire_core
)

enable_project_warnings(wildfire_sim)

# --------------------------------------------------
# Optional geographical input library
# --------------------------------------------------

option(
    WILDFIRE_ENABLE_GDAL
    "Build GDAL-based geographical input support"
    OFF
)

if(WILDFIRE_ENABLE_GDAL)

    find_package(GDAL REQUIRED)

    add_library(wildfire_geo STATIC
        src/GeoRaster.cpp
        src/GeoInitialization.cpp
    )

    target_include_directories(wildfire_geo PUBLIC
        ${PROJECT_SOURCE_DIR}/include
    )

    target_link_libraries(wildfire_geo
        PUBLIC wildfire_core
        PRIVATE GDAL::GDAL
    )

    enable_project_warnings(wildfire_geo)

    add_executable(wildfire_geo_init
        src/geo_init_main.cpp
    )

    target_link_libraries(wildfire_geo_init PRIVATE
        wildfire_geo
    )

    enable_project_warnings(wildfire_geo_init)

endif()

# --------------------------------------------------
# Correctness testing
# --------------------------------------------------

include(CTest)

if(BUILD_TESTING)

    function(add_wildfire_test test_name)

        add_executable(${test_name}
            tests/${test_name}.cpp
        )

        target_link_libraries(${test_name} PRIVATE
            wildfire_core
        )

        enable_project_warnings(${test_name})

        # Keep assertions active in optimized builds.
        if(CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
            target_compile_options(${test_name} PRIVATE
                -UNDEBUG
            )
        elseif(MSVC)
            target_compile_options(${test_name} PRIVATE
                /UNDEBUG
            )
        endif()

        add_test(
            NAME ${test_name}
            COMMAND ${test_name}
        )

    endfunction()

    add_wildfire_test(test_grid)
    add_wildfire_test(test_fire_state)
    add_wildfire_test(test_spread_model)
    add_wildfire_test(test_sequential_runner)
    add_wildfire_test(test_simulation_correctness)
    add_wildfire_test(test_arrival_time)

    if(WILDFIRE_ENABLE_GDAL)

        add_executable(test_geo_raster
            tests/test_geo_raster.cpp
        )

        target_link_libraries(test_geo_raster PRIVATE
            wildfire_geo
            GDAL::GDAL
        )

        enable_project_warnings(test_geo_raster)

        if(CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
            target_compile_options(
                test_geo_raster PRIVATE -UNDEBUG
            )
        elseif(MSVC)
            target_compile_options(
                test_geo_raster PRIVATE /UNDEBUG
            )
        endif()

        add_test(
            NAME test_geo_raster
            COMMAND test_geo_raster
        )

    endif()

endif()


# --------------------------------------------------
# Historical ignition integration
# --------------------------------------------------

target_sources(wildfire_core PRIVATE
    src/HistoricalIgnition.cpp
)

if(BUILD_TESTING)
    add_wildfire_test(test_historical_ignition)
endif()

if(WILDFIRE_ENABLE_GDAL)

    add_executable(wildfire_historical_sim
        src/historical_sim_main.cpp
    )

    target_link_libraries(
        wildfire_historical_sim PRIVATE
        wildfire_geo
    )

    enable_project_warnings(
        wildfire_historical_sim
    )

endif()


# --------------------------------------------------
# Geographical output integration
# --------------------------------------------------

if(WILDFIRE_ENABLE_GDAL)

    target_sources(wildfire_geo PRIVATE
        src/GeoOutput.cpp
    )

    if(BUILD_TESTING)

        add_executable(test_geo_output
            tests/test_geo_output.cpp
        )

        target_link_libraries(test_geo_output PRIVATE
            wildfire_geo
            GDAL::GDAL
        )

        enable_project_warnings(test_geo_output)

        if(CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
            target_compile_options(
                test_geo_output PRIVATE -UNDEBUG
            )
        elseif(MSVC)
            target_compile_options(
                test_geo_output PRIVATE /UNDEBUG
            )
        endif()

        add_test(
            NAME test_geo_output
            COMMAND test_geo_output
        )

    endif()

endif()


# --------------------------------------------------
# Environmental weather integration
# --------------------------------------------------

target_sources(wildfire_core PRIVATE
    src/WeatherData.cpp
)

if(BUILD_TESTING)
    add_wildfire_test(test_weather_data)
endif()

add_executable(wildfire_weather_validate
    src/weather_validate_main.cpp
)

target_link_libraries(
    wildfire_weather_validate PRIVATE
    wildfire_core
)

enable_project_warnings(
    wildfire_weather_validate
)


# --------------------------------------------------
# Environmental spread-rate model
# --------------------------------------------------

target_sources(wildfire_core PRIVATE
    src/EnvironmentalSpread.cpp
    src/ScenarioConfig.cpp
    src/WeatherPerturbation.cpp
)

if(BUILD_TESTING)
    add_wildfire_test(test_environmental_spread)
    add_wildfire_test(test_scenario_config)
    add_wildfire_test(test_weather_perturbation)
endif()


# --------------------------------------------------
# Environmental physical propagation
# --------------------------------------------------

target_sources(wildfire_core PRIVATE
    src/EnvironmentalRunner.cpp
)

if(BUILD_TESTING)
    add_wildfire_test(test_environmental_runner)
endif()

# --------------------------------------------------
# Historical environmental simulation
# --------------------------------------------------

if(WILDFIRE_ENABLE_GDAL)

    add_executable(wildfire_environmental_sim
        src/environmental_sim_main.cpp
    )

    target_link_libraries(
        wildfire_environmental_sim PRIVATE
        wildfire_geo
    )

    enable_project_warnings(
        wildfire_environmental_sim
    )

endif()

# --------------------------------------------------
# Physical geographical output correctness
# --------------------------------------------------

if(WILDFIRE_ENABLE_GDAL AND BUILD_TESTING)

    add_executable(test_physical_geo_output
        tests/test_physical_geo_output.cpp
    )

    target_link_libraries(
        test_physical_geo_output PRIVATE
        wildfire_geo
        GDAL::GDAL
    )

    enable_project_warnings(
        test_physical_geo_output
    )

    add_test(
        NAME test_physical_geo_output
        COMMAND test_physical_geo_output
    )

endif()


# --------------------------------------------------
# Optional OpenMP environmental propagation
# --------------------------------------------------

option(
    WILDFIRE_ENABLE_OPENMP
    "Enable OpenMP environmental propagation"
    OFF
)

if(WILDFIRE_ENABLE_OPENMP)

    find_package(OpenMP REQUIRED COMPONENTS CXX)

    target_link_libraries(
        wildfire_core PUBLIC
        OpenMP::OpenMP_CXX
    )

    target_compile_definitions(
        wildfire_core PUBLIC
        WILDFIRE_HAS_OPENMP=1
    )

    if(BUILD_TESTING)
        add_wildfire_test(test_environmental_openmp)
    endif()

endif()


# --------------------------------------------------
# Optional MPI distributed-memory propagation
# --------------------------------------------------

option(
    WILDFIRE_ENABLE_MPI
    "Enable MPI distributed-memory propagation"
    OFF
)

if(WILDFIRE_ENABLE_MPI)

    find_package(MPI REQUIRED COMPONENTS CXX)

    add_library(wildfire_mpi STATIC

        src/DomainDecomposition.cpp

    )

    target_link_libraries(wildfire_mpi PUBLIC

        wildfire_core

        MPI::MPI_CXX

    )

    target_compile_definitions(wildfire_mpi PUBLIC

        WILDFIRE_HAS_MPI=1

    )

    enable_project_warnings(wildfire_mpi)

    if(BUILD_TESTING)

        add_executable(test_domain_decomposition

            tests/test_domain_decomposition.cpp

        )

        target_link_libraries(
            test_domain_decomposition PRIVATE
            wildfire_mpi
        )

        enable_project_warnings(
            test_domain_decomposition
        )

        add_test(
            NAME test_domain_decomposition
            COMMAND test_domain_decomposition
        )

    endif()

endif()


# --------------------------------------------------
# MPI halo exchange integration
# --------------------------------------------------

if(WILDFIRE_ENABLE_MPI)

    target_sources(wildfire_mpi PRIVATE

        src/HaloExchange.cpp

    )

    # Use the standard MPI C API from C++.
    # Avoid deprecated MPI C++ bindings.

    target_compile_definitions(wildfire_mpi PUBLIC

        OMPI_SKIP_MPICXX=1
        MPICH_SKIP_MPICXX=1

    )

    if(BUILD_TESTING)

        add_executable(test_halo_exchange

            tests/test_halo_exchange.cpp

        )

        target_link_libraries(

            test_halo_exchange PRIVATE

            wildfire_mpi

        )

        enable_project_warnings(
            test_halo_exchange
        )

        foreach(ranks IN ITEMS 1 2 3 4 8)

            add_test(

                NAME test_halo_exchange_${ranks}

                COMMAND

                    ${MPIEXEC_EXECUTABLE}

                    ${MPIEXEC_NUMPROC_FLAG} ${ranks}

                    ${MPIEXEC_PREFLAGS}

                    $<TARGET_FILE:test_halo_exchange>

                    ${MPIEXEC_POSTFLAGS}

            )

            set_tests_properties(

                test_halo_exchange_${ranks}

                PROPERTIES

                    TIMEOUT 60

                    PROCESSORS ${ranks}

            )

        endforeach()

    endif()

endif()


# --------------------------------------------------
# MPI environmental runner integration
# --------------------------------------------------

if(WILDFIRE_ENABLE_MPI)

    target_sources(wildfire_mpi PRIVATE
        src/MPIEnvironmentalRunner.cpp
    )

endif()


# --------------------------------------------------
# MPI environmental equivalence testing
# --------------------------------------------------

if(WILDFIRE_ENABLE_MPI AND BUILD_TESTING)

    add_executable(test_environmental_mpi

        tests/test_environmental_mpi.cpp

    )

    target_link_libraries(

        test_environmental_mpi PRIVATE

        wildfire_mpi

    )

    enable_project_warnings(test_environmental_mpi)

    foreach(ranks IN ITEMS 1 2 3 4 8)

        add_test(

            NAME test_environmental_mpi_${ranks}

            COMMAND

                ${MPIEXEC_EXECUTABLE}

                ${MPIEXEC_NUMPROC_FLAG} ${ranks}

                ${MPIEXEC_PREFLAGS}

                $<TARGET_FILE:test_environmental_mpi>

                ${MPIEXEC_POSTFLAGS}

        )

        set_tests_properties(

            test_environmental_mpi_${ranks}

            PROPERTIES

                TIMEOUT 120

                PROCESSORS ${ranks}

        )

    endforeach()

endif()


# --------------------------------------------------
# Portable geographical grid exporter
# --------------------------------------------------

if(WILDFIRE_ENABLE_GDAL)

    add_executable(wildfire_export_portable_grid

        src/export_portable_grid_main.cpp

    )

    target_link_libraries(

        wildfire_export_portable_grid PRIVATE

        wildfire_geo

    )

    enable_project_warnings(
        wildfire_export_portable_grid
    )

endif()


# --------------------------------------------------
# Portable MPI geographical application
# --------------------------------------------------

if(WILDFIRE_ENABLE_MPI)

    add_executable(wildfire_mpi_environmental_sim

        src/mpi_environmental_sim_main.cpp

    )

    target_link_libraries(

        wildfire_mpi_environmental_sim PRIVATE

        wildfire_mpi

    )

    enable_project_warnings(
        wildfire_mpi_environmental_sim
    )

endif()

# MPI weak scaling application

if(WILDFIRE_ENABLE_MPI)

    add_executable(wildfire_mpi_weak_scaling
        src/mpi_weak_scaling_main.cpp
    )

    target_link_libraries(wildfire_mpi_weak_scaling PRIVATE
        wildfire_mpi
    )

    enable_project_warnings(wildfire_mpi_weak_scaling)

endif()


# --------------------------------------------------
# Optional universal Python runner regression tests
# --------------------------------------------------

option(
    WILDFIRE_ENABLE_RUNNER_TESTS
    "Enable universal project runner regression tests"
    OFF
)

if(BUILD_TESTING AND WILDFIRE_ENABLE_RUNNER_TESTS)

    find_package(Python3 REQUIRED COMPONENTS Interpreter)

    add_test(
        NAME test_project_runner
        COMMAND
            ${Python3_EXECUTABLE}
            ${PROJECT_SOURCE_DIR}/tests/test_project_runner.py
    )

    set_tests_properties(
        test_project_runner
        PROPERTIES TIMEOUT 60
    )

endif()

# --------------------------------------------------
# Optional CUDA environmental propagation (Experiment 011)
# --------------------------------------------------

option(
    WILDFIRE_ENABLE_CUDA
    "Build CUDA environmental propagation"
    OFF
)

if(WILDFIRE_ENABLE_CUDA)

    if(CMAKE_VERSION VERSION_LESS 3.18)
        message(FATAL_ERROR "CUDA backend requires CMake 3.18 or later")
    endif()

    enable_language(CUDA)
    find_package(CUDAToolkit REQUIRED)

    add_library(wildfire_cuda STATIC
        src/CUDAEnvironmentalRunner.cu
    )

    set_target_properties(wildfire_cuda PROPERTIES
        CUDA_STANDARD 17
        CUDA_STANDARD_REQUIRED ON
        CUDA_EXTENSIONS OFF
    )

    target_link_libraries(wildfire_cuda PUBLIC
        wildfire_core
        CUDA::cudart
    )

    # Match the double-precision CPU arithmetic contract.
    target_compile_options(wildfire_cuda PRIVATE
        $<$<COMPILE_LANGUAGE:CUDA>:--fmad=false>
        $<$<COMPILE_LANGUAGE:CUDA>:--prec-div=true>
        $<$<COMPILE_LANGUAGE:CUDA>:--prec-sqrt=true>
        $<$<COMPILE_LANGUAGE:CUDA>:--ftz=false>
    )

    add_executable(wildfire_cuda_environmental_sim
        src/cuda_environmental_sim_main.cpp
    )

    target_link_libraries(wildfire_cuda_environmental_sim PRIVATE
        wildfire_cuda
    )

    enable_project_warnings(wildfire_cuda_environmental_sim)

    if(BUILD_TESTING)

        add_executable(test_environmental_cuda
            tests/test_environmental_cuda.cpp
        )

        target_link_libraries(test_environmental_cuda PRIVATE
            wildfire_cuda
        )

        enable_project_warnings(test_environmental_cuda)

        add_test(NAME test_environmental_cuda
                 COMMAND test_environmental_cuda)

        set_tests_properties(test_environmental_cuda PROPERTIES
            TIMEOUT 180
            LABELS "cuda"
            RUN_SERIAL TRUE
        )

    endif()

endif()

# --------------------------------------------------
# Portable sequential reference application
# --------------------------------------------------

add_executable(wildfire_portable_sequential_sim
    src/portable_sequential_sim_main.cpp
)

target_link_libraries(wildfire_portable_sequential_sim PRIVATE
    wildfire_core
)

enable_project_warnings(wildfire_portable_sequential_sim)

# CUDA workflow orchestration tests require no GPU or CUDA Toolkit.
if(BUILD_TESTING AND WILDFIRE_ENABLE_RUNNER_TESTS)
    find_package(Python3 REQUIRED COMPONENTS Interpreter)
    add_test(NAME test_cuda_workflow
             COMMAND ${Python3_EXECUTABLE}
                     ${PROJECT_SOURCE_DIR}/tests/test_cuda_workflow.py)
    set_tests_properties(test_cuda_workflow PROPERTIES TIMEOUT 60)
endif()
