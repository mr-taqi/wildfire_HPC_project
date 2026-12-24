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

endif()
