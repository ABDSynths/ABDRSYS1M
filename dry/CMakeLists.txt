cmake_minimum_required(VERSION 3.22)
project(ABDRSYS1M VERSION 0.1.1 LANGUAGES C CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

if(MSVC)
    set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")
endif()

if(DEFINED ENV{ABDSHARED_CODE_DIR} AND NOT DEFINED ABDSHARED_CODE_DIR)
    set(ABDSHARED_CODE_DIR "$ENV{ABDSHARED_CODE_DIR}")
endif()
if(NOT DEFINED ABDSHARED_CODE_DIR OR "${ABDSHARED_CODE_DIR}" STREQUAL "")
    set(ABDSHARED_CODE_DIR "${CMAKE_CURRENT_LIST_DIR}/../../ABDShared/Code")
endif()
include("${ABDSHARED_CODE_DIR}/PluginWrapper/ABDRSynthTemplate.cmake")

get_filename_component(_root "${CMAKE_CURRENT_LIST_DIR}/.." ABSOLUTE)
include("${_root}/DspSources.cmake")

abd_synth_template_dry(
    TARGET ABDRSYS1M
    ROOT_DIR "${_root}"
    ENGINE_LIB abdrsys1m_engine
    SOURCES ${ABDRSYS1M_ADAPTER_SOURCES}
    COMPILE_DEFS ABDRSYS1M_HAS_WORKSPACE_SEEDER=1
    LINK_LIBS ABDShared::Sys1mSynth ABDShared::SynthCore ABDShared::DspCore ABDShared::ScopeCoreHeaders ABDShared::DiagnosticProbe ABDShared::PluginWrapper
    GOLDEN_FILE "${_root}/Tests/fixtures/golden_audio.json"
)

enable_testing()
abd_add_synth_headless_test(
    NAME ABDRSYS1M_DrySmoke
    ROOT_DIR "${_root}"
    SOURCES "${_root}/Tests/Abdrsys1mDrySmoke.cpp"
    LINK_LIBS abdrsys1m_engine
)
