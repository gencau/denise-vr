cmake_minimum_required(VERSION 3.16)
project(denise-brain CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)
set(CMAKE_CXX_EXTENSIONS OFF)

add_library(denise-brain-core STATIC 
            src/input.cpp
            )

target_include_directories(denise-brain-core PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/include)
target_compile_options(denise-brain-core PRIVATE -Wall -Wextra -Wpedantic)

# Tests
include(FetchContent)
FetchContent_Declare(googletest
    URL https://github.com/google/googletest/archive/refs/tags/v1.17.0.zip)
FetchContent_MakeAvailable(googletest)

FetchContent_Declare(json URL https://github.com/nlohmann/json/releases/download/v3.12.0/json.tar.xz)
FetchContent_MakeAvailable(json)

enable_testing()
add_executable(denise-brain-tests
                tests/test_input.cpp
                )
target_link_libraries(denise-brain-tests PRIVATE denise-brain-core GTest::gtest_main)
include(GoogleTest)
gtest_discover_tests(denise-brain-tests)

FetchContent_Declare(tomlplusplus
    URL https://github.com/marzer/tomlplusplus/archive/refs/tags/v3.5.2.zip)
FetchContent_MakeAvailable(tomlplusplus)

target_link_libraries(denise-brain-core PUBLIC nlohmann_json::nlohmann_json)
target_link_libraries(denise-brain-core PRIVATE tomlplusplus::tomlplusplus)

