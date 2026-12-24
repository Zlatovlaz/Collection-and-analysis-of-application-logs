cmake_minimum_required(VERSION 3.28)
project(log_agent LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 23)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

include(FetchContent)

option(LOG_AGENT_BUILD_TESTS "Build log-agent integration tests" ON)

set(BUILD_CURL_EXE OFF CACHE BOOL "" FORCE)
set(BUILD_TESTING OFF CACHE BOOL "" FORCE)
set(BUILD_SHARED_LIBS OFF CACHE BOOL "" FORCE)
set(CURL_USE_OPENSSL ON CACHE BOOL "" FORCE)

FetchContent_Declare(
    curl
    GIT_REPOSITORY https://github.com/curl/curl.git
    GIT_TAG curl-8_23_0
    GIT_SHALLOW TRUE
)

FetchContent_Declare(
    nlohmann_json
    GIT_REPOSITORY https://github.com/nlohmann/json.git
    GIT_TAG v3.12.0
    GIT_SHALLOW TRUE
)

FetchContent_MakeAvailable(curl nlohmann_json)

add_executable(log-agent src/main.cpp)
target_sources(log-agent PRIVATE FILE_SET CXX_MODULES FILES src/log_agent.cppm)
target_compile_options(log-agent PRIVATE -Wall -Wextra -Wpedantic)
target_link_libraries(log-agent PRIVATE CURL::libcurl nlohmann_json::nlohmann_json)

if(LOG_AGENT_BUILD_TESTS)
    find_package(Python3 COMPONENTS Interpreter REQUIRED)
    enable_testing()
    add_test(
        NAME log-agent-integration
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tests/test_agent.py $<TARGET_FILE:log-agent>
    )
endif()
