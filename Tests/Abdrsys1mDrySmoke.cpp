#include "Plugin/Abdrsys1mPluginAdapter.h"

#include <cmath>
#include <cstdio>
#include <memory>
#include <string>
#include <vector>

int main()
{
    int passed = 0, failed = 0;
    auto check = [&](bool cond, const char* msg) {
        if (cond) { ++passed; std::printf("[PASS] %s\n", msg); }
        else      { ++failed; std::printf("[FAIL] %s\n", msg); }
    };

    auto pluginPtr = std::make_unique<abd::sys1m::plugin::Abdrsys1mPluginEngine>();
    auto& plugin = *pluginPtr;
    check(std::string(plugin.getEngineTypeId()) == "sys1m_synth", "typeId == sys1m_synth");
    check(std::string(plugin.getEngineDisplayName()) == "ABDRSYS1M", "displayName == ABDRSYS1M");
    check(plugin.getParamCount() == 73u, "paramCount == 73");
    check(plugin.getFactoryPresetCount() == 24, "factoryPresetCount == 24");
    check(std::string(plugin.getFactoryPresetName(0)) == "Init ACB Saw", "preset 0 == Init ACB Saw");

    plugin.prepare(48000.0, 256);
    check(plugin.loadFactoryPreset(1), "loads preset 1 (SuperSaw Anthem)");
    plugin.noteOn(60, 0.9f, 0.0f);
    std::vector<float> bufL(256, 0.0f), bufR(256, 0.0f);
    double energy = 0.0;
    bool finite = true;
    for (int b = 0; b < 12; ++b)
    {
        (void)plugin.renderBlock(bufL.data(), bufR.data(), 256);
        for (int i = 0; i < 256; ++i)
        {
            if (!std::isfinite(bufL[i]) || !std::isfinite(bufR[i])) finite = false;
            energy += static_cast<double>(bufL[i]) * bufL[i] + static_cast<double>(bufR[i]) * bufR[i];
        }
    }
    check(finite && energy > 1.0e-6, "Renders finite non-silent stereo audio");
    plugin.allNotesOff();
    plugin.reset();

    float cutoff = 0.0f;
    check(plugin.setParamByKey("lpf_cutoff", 830.0f) && plugin.getParamByKey("lpf_cutoff", cutoff)
          && std::abs(cutoff - 830.0f) < 1.0f, "Flat param key lpf_cutoff round-trip");

    const std::string stateJson = plugin.serializeStateJson();
    check(!stateJson.empty() && plugin.deserializeStateJson(stateJson), "State JSON round-trip");

    const std::string presets = plugin.handleCustomBridgeCall("getFactoryPresets", "");
    check(presets.find("\"presets\":[{\"index\":0,") != std::string::npos
          && presets.find("\"name\":\"Init ACB Saw\"") != std::string::npos, "RPC getFactoryPresets");
    const std::string bank = plugin.handleCustomBridgeCall("getBankStatus", "");
    const std::string tel = plugin.handleCustomBridgeCall("getTelemetryJson", "");
    const std::string rpcState = plugin.handleCustomBridgeCall("getStateJson", "");
    const std::string unk = plugin.handleCustomBridgeCall("noSuchMethod", "");
    const std::string prmRes = plugin.handleCustomBridgeCall("exportPrmText", "");
    check(bank.find("\"presetCount\":24") != std::string::npos, "RPC getBankStatus presetCount 24");
    check(tel.find("\"peakL\":") != std::string::npos, "RPC getTelemetryJson");
    check(rpcState.find("\"schemaVersion\":2") != std::string::npos, "RPC getStateJson schemaVersion 2");
    check(unk == "{\"ok\":false,\"error\":\"unknown_method\"}", "RPC unknown_method");
    check(prmRes.find("\"ok\":true") != std::string::npos && prmRes.find("LFO_WAVE(") != std::string::npos,
          "RPC exportPrmText returns valid PRM");

    std::printf("ABDRSYS1M_DrySmoke: %d passed, %d failed\n", passed, failed);
    return failed == 0 ? 0 : 1;
}
