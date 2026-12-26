cmake_minimum_required(VERSION 3.22)
project(ABDRSYS1M VERSION 0.1.0 LANGUAGES C CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

if(MSVC)
    set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")
endif()

if(DEFINED ENV{ABDSHARED_CODE_DIR} AND NOT DEFINED ABDSHARED_CODE_DIR)
    set(ABDSHARED_CODE_DIR "$ENV{ABDSHARED_CODE_DIR}")
endif()
if(NOT DEFINED ABDSHARED_CODE_DIR)
    set(ABDSHARED_CODE_DIR "${CMAKE_CURRENT_LIST_DIR}/../../ABDShared/Code")
endif()
set(ABDSHARED_CODE_DIR "${ABDSHARED_CODE_DIR}" CACHE PATH "Path to ABDShared Code directory")

include("${ABDSHARED_CODE_DIR}/PluginWrapper/PluginWrapper.cmake")
abd_init_dry_project()
add_subdirectory("${ABDSHARED_CODE_DIR}" "${CMAKE_BINARY_DIR}/ABDShared_build")
include("${ABDSHARED_CODE_DIR}/PluginWrapper/SynthFactory.cmake")

get_filename_component(_root "${CMAKE_CURRENT_LIST_DIR}/.." ABSOLUTE)
include("${_root}/DspSources.cmake")

abd_declare_synth_engine(
    TARGET abdrsys1m_engine
    ROOT_DIR "${_root}"
    SOURCES ${ABDRSYS1M_ADAPTER_SOURCES}
    COMPILE_DEFS ABDRSYS1M_HAS_WORKSPACE_SEEDER=1
    LINK_LIBS ABDShared::Sys1mSynth ABDShared::SynthCore ABDShared::DspCore ABDShared::ScopeCoreHeaders ABDShared::DiagnosticProbe ABDShared::PluginWrapper
)

abd_declare_synth_plugin_from_manifest(
    TARGET ABDRSYS1M
    ROOT_DIR "${_root}"
    ENGINE_LIB abdrsys1m_engine
    VERSION "0.1.0"
)

enable_testing()
abd_add_synth_headless_test(
    NAME ABDRSYS1M_DrySmoke
    ROOT_DIR "${_root}"
    SOURCES "${_root}/Tests/Abdrsys1mDrySmoke.cpp"
    LINK_LIBS abdrsys1m_engine
)
abd_add_synth_tier1_gate(
    TARGET ABDRSYS1M_Tier1Gate
    PLUGIN_TARGET ABDRSYS1M
    ENGINE_LIB abdrsys1m_engine
    GOLDEN_FILE "${_root}/Tests/fixtures/golden_audio.json"
)
