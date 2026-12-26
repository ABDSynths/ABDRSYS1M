cmake_minimum_required(VERSION 3.22)
project(ABDRSYS1M_WASM LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

set(ABDSHARED_CODE_DIR "${CMAKE_CURRENT_SOURCE_DIR}/../../ABDShared/Code")
set(ABDSHARED_BUILD_SYNTHCORE_TESTS OFF CACHE BOOL "" FORCE)
set(ABDSHARED_BUILD_SYNTHENGINES_TESTS OFF CACHE BOOL "" FORCE)
set(ABDSHARED_BUILD_DSPCORE_TESTS OFF CACHE BOOL "" FORCE)
set(ABDSHARED_BUILD_DSPEFFECTS_TESTS OFF CACHE BOOL "" FORCE)
set(ABDSHARED_BUILD_HARDWAREDRIVERS OFF CACHE BOOL "" FORCE)
set(ABDSHARED_BUILD_HARDWAREMIDIDETECT OFF CACHE BOOL "" FORCE)
set(ABDSHARED_BUILD_BANKMANAGER OFF CACHE BOOL "" FORCE)
set(ABDSHARED_BUILD_PLUGINWRAPPER OFF CACHE BOOL "" FORCE)

add_subdirectory("${ABDSHARED_CODE_DIR}" "${CMAKE_BINARY_DIR}/ABDShared_build")
include("${ABDSHARED_CODE_DIR}/PluginWrapper/WasmWrapper.cmake")
include("${CMAKE_CURRENT_SOURCE_DIR}/../DspSources.cmake")

add_library(abdrsys1m_wasm_engine STATIC ${ABDRSYS1M_ADAPTER_SOURCES})
target_include_directories(abdrsys1m_wasm_engine PUBLIC
    "${CMAKE_CURRENT_SOURCE_DIR}/../Source"
    "${ABDSHARED_CODE_DIR}"
    "${ABDSHARED_CODE_DIR}/../SDKs/choc"
)
target_compile_definitions(abdrsys1m_wasm_engine PUBLIC __EMSCRIPTEN__=1)
target_compile_options(abdrsys1m_wasm_engine PRIVATE -ffp-contract=off)
target_link_libraries(abdrsys1m_wasm_engine PUBLIC
    ABDShared::Sys1mSynth
    ABDShared::SynthCore
    ABDShared::DspCore
    ABDShared::ScopeCoreHeaders
    ABDShared::DiagnosticProbe
)

abd_add_wasm_plugin(
    TARGET abdrsys1m_dsp
    OUTPUT_NAME abdrsys1m_dsp
    ENGINE_LIB abdrsys1m_wasm_engine
    INITIAL_MEMORY 33554432
)
