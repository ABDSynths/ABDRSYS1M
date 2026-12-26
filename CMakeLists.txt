cmake_minimum_required(VERSION 3.22)
project(ABDRSYS1M_Headless VERSION 0.1.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

if(MSVC)
    set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")
endif()

if(NOT ABDSHARED_CODE_DIR)
    set(ABDSHARED_CODE_DIR "${CMAKE_CURRENT_LIST_DIR}/../ABDShared/Code")
endif()
set(ABDSHARED_BUILD_SYNTHCORE_TESTS OFF CACHE BOOL "" FORCE)
set(ABDSHARED_BUILD_SYNTHENGINES_TESTS OFF CACHE BOOL "" FORCE)
set(ABDSHARED_BUILD_DSPCORE_TESTS OFF CACHE BOOL "" FORCE)
set(ABDSHARED_BUILD_DSPEFFECTS_TESTS OFF CACHE BOOL "" FORCE)
set(ABDSHARED_BUILD_HARDWAREDRIVERS OFF CACHE BOOL "" FORCE)
set(ABDSHARED_BUILD_HARDWAREMIDIDETECT OFF CACHE BOOL "" FORCE)
set(ABDSHARED_BUILD_BANKMANAGER OFF CACHE BOOL "" FORCE)
set(ABDSHARED_BUILD_PLUGINWRAPPER OFF CACHE BOOL "" FORCE)

add_subdirectory("${ABDSHARED_CODE_DIR}" "${CMAKE_BINARY_DIR}/ABDShared_build")
include("${ABDSHARED_CODE_DIR}/PluginWrapper/SynthFactory.cmake")
include("${CMAKE_CURRENT_LIST_DIR}/DspSources.cmake")

add_library(abdrsys1m_dsp INTERFACE)
target_include_directories(abdrsys1m_dsp INTERFACE "${CMAKE_CURRENT_LIST_DIR}/Source" "${ABDSHARED_CODE_DIR}")
target_link_libraries(abdrsys1m_dsp INTERFACE ABDShared::Sys1mSynth)

enable_testing()

set(_libs ABDShared::Sys1mSynth ABDShared::SynthCore ABDShared::DspCore ABDShared::ScopeCoreHeaders ABDShared::DiagnosticProbe ABDShared::Testing)
abd_add_synth_headless_test(NAME Sys1mDspTests ROOT_DIR "${CMAKE_CURRENT_LIST_DIR}" SOURCES Tests/Sys1mDspTests.cpp ${ABDRSYS1M_DSP_SOURCES} LINK_LIBS ${_libs})
abd_add_synth_headless_test(NAME ABDRSYS1M_PluginAdapterTests ROOT_DIR "${CMAKE_CURRENT_LIST_DIR}" SOURCES Tests/Abdrsys1mPluginAdapterTests.cpp ${ABDRSYS1M_ADAPTER_SOURCES} LINK_LIBS ${_libs})
abd_add_synth_headless_test(NAME ABDRSYS1M_AudioThreadSafetyTests ROOT_DIR "${CMAKE_CURRENT_LIST_DIR}" SOURCES Tests/Abdrsys1mAudioThreadSafetyTests.cpp ${ABDRSYS1M_ADAPTER_SOURCES} LINK_LIBS ${_libs})
abd_add_synth_headless_test(NAME ABDRSYS1M_DrySmoke ROOT_DIR "${CMAKE_CURRENT_LIST_DIR}" SOURCES Tests/Abdrsys1mDrySmoke.cpp ${ABDRSYS1M_ADAPTER_SOURCES} LINK_LIBS ${_libs})

add_executable(Sys1mRenderCli Tests/Sys1mRenderCli.cpp)
target_link_libraries(Sys1mRenderCli PRIVATE abdrsys1m_dsp)
