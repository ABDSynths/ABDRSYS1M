#include "Plugin/Abdrsys1mPluginAdapter.h"
#include "Dsp/Sys1mCddBridge.h"
#include "Generated/EmbeddedFactoryBank.gen.h"
#include "Testing/RtAllocationGuard.h"
ABD_INSTALL_GLOBAL_RT_NEW_HOOKS()

#include <array>
#include <cmath>
#include <cstdio>

int main()
{
    int failed = 0;
    auto check = [&](bool c, const char* m) {
        std::printf("  [%s] %s\n", c ? "PASS" : "FAIL", m);
        if (!c) ++failed;
    };

    auto eng = abd::plugin::createPluginEngine();
    eng->prepare(48000.0, 128);
    check(eng->getParamCount() == 73u, "73 SSOT parameters");

    eng->noteOn(60, 0.9f);
    std::array<float, 128> l {}, r {};
    float pk = 0.0f;
    for (int b = 0; b < 6; ++b)
    {
        (void)eng->renderBlock(l.data(), r.data(), 128);
        for (float s : l) pk = std::max(pk, std::abs(s));
    }
    check(pk > 0.005f && std::isfinite(pk), "noteOn renders audible finite stereo audio");

    // Non-destructive bypass tail drain
    (void)eng->setParamByKey("reverb_level", 90.0f);
    (void)eng->setParamByKey("delay_level", 85.0f);
    for (int b = 0; b < 16; ++b) (void)eng->renderBlock(l.data(), r.data(), 128);
    eng->allNotesOff();
    auto* sysEng = static_cast<abd::sys1m::plugin::Abdrsys1mPluginEngine*>(eng.get());
    float bypassPeak = 0.0f;
    for (int b = 0; b < 4; ++b)
    {
        sysEng->processBlockBypassed(l.data(), r.data(), 128);
        for (float s : l) bypassPeak = std::max(bypassPeak, std::abs(s));
    }
    check(bypassPeak > 1e-4f && std::isfinite(bypassPeak), "processBlockBypassed drains FX tail non-destructively");

    // Real .abdbank mountBankMemory & path traversal rejection
    check(eng->mountBankMemory(ABDRSYS1M::Registry::kRolandSystem1mAbdbank.data(),
                               ABDRSYS1M::Registry::kRolandSystem1mAbdbank.size()),
          "mountBankMemory loads real embedded .abdbank v2");
    const std::array<std::uint8_t, 32> garbage { 1, 2, 3, 4 };
    check(!eng->mountBankMemory(garbage.data(), garbage.size()), "mountBankMemory rejects invalid bytes");
    check(eng->handleCustomBridgeCall("mountBankFromFile", R"({"filePath":"../evil.abdbank"})") == R"({"ok":false})",
          "rejects path traversal");
    check(eng->handleCustomBridgeCall("noSuchMethod", "{}") == R"({"ok":false,"error":"unknown_method"})",
          "returns canonical unknown_method");

    float v = 0.0f;
    check(eng->setParamByKey("lpf_cutoff", 1234.0f) && eng->getParamByKey("lpf_cutoff", v)
          && std::abs(v - 1234.0f) < 1.0f, "physical param lpf_cutoff round-trip");
    const auto lpfIdx = static_cast<std::size_t>(abd::sys1m::dsp::findParamIndexById("lpf_cutoff"));
    check(std::abs(abd::sys1m::dsp::domainToNormalizedByIndex(lpfIdx, 830.28f) * 127.0f - 64.0f) < 0.05f,
          "domainToNormalizedByIndex(lpf_cutoff, 830.28Hz) == CC64");
    const std::uint8_t cc3_64[3] = { 0xB0u, 3u, 64u };
    eng->handleRawMidi(cc3_64, 3u);
    (void)eng->renderBlock(l.data(), r.data(), 128);
    check(eng->getParamByKey("lpf_cutoff", v) && std::abs(v - 830.28f) < 0.05f, "CC3=64 maps to 830.28 Hz");
    check(eng->setParamByKey("lfo_rate", 12.0f) && eng->getParamByKey("lfo_rate", v)
          && std::abs(v - 12.0f) < 0.05f, "lfo_rate 12.0 Hz round-trip");
    check(eng->setParamByKey("delay_time", 214.0f) && eng->getParamByKey("delay_time", v)
          && std::abs(v - 214.0f) < 0.05f, "delay_time 214.0 ms round-trip");

    abd::testing::RtAllocationGuard g;
    eng->noteOn(64, 0.8f);
    (void)eng->renderBlock(l.data(), r.data(), 128);
    eng->allNotesOff();
    check(g.isZeroAlloc(), "0 RT heap allocations in audio loop");
    return failed == 0 ? 0 : 1;
}
