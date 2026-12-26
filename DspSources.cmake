set(ABDRSYS1M_DSP_SOURCES
    "${CMAKE_CURRENT_LIST_DIR}/Source/Dsp/Sys1mVoice.cpp"
    "${CMAKE_CURRENT_LIST_DIR}/Source/Dsp/Sys1mEngine.cpp"
)

set(ABDRSYS1M_ADAPTER_SOURCES
    ${ABDRSYS1M_DSP_SOURCES}
    "${CMAKE_CURRENT_LIST_DIR}/Source/Plugin/Abdrsys1mPluginAdapter.cpp"
    "${CMAKE_CURRENT_LIST_DIR}/Source/Plugin/Abdrsys1mPluginAudio.cpp"
    "${CMAKE_CURRENT_LIST_DIR}/Source/Plugin/Abdrsys1mPluginRpc.cpp"
)
