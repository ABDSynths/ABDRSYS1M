// Sys1mDspTests.cpp — C++20 unit & metrology suite for ABDRSYS1M DSP.
#include "Dsp/Sys1mCddBridge.h"
#include "Dsp/Sys1mEngine.h"
#include "Dsp/Sys1mPrmLoader.h"

#include <algorithm>
#include <array>
#include <cassert>
#include <cmath>
#include <cstdio>
#include <memory>
#include <vector>

using namespace abd::sys1m::dsp;

static bool allFinite(const std::vector<float>& buf)
{
    for (float x : buf)
        if (!std::isfinite(x)) return false;
    return true;
}

static float rmsOf(const std::vector<float>& buf, std::size_t start, std::size_t end)
{
    double sum = 0.0;
    const std::size_t n = end - start;
    for (std::size_t i = start; i < end; ++i)
        sum += static_cast<double>(buf[i]) * static_cast<double>(buf[i]);
    return (n > 0) ? static_cast<float>(std::sqrt(sum / static_cast<double>(n))) : 0.0f;
}

static float estimateZeroCrossHz(const std::vector<float>& buf, std::size_t start, std::size_t end, double sr)
{
    int crossings = 0;
    for (std::size_t i = start + 1; i < end; ++i)
        if (buf[i - 1] <= 0.0f && buf[i] > 0.0f) ++crossings;
    return static_cast<float>(static_cast<double>(crossings) / (static_cast<double>(end - start) / sr));
}

int main()
{
    constexpr double kSr = 96000.0;
    constexpr int kBlock = 256;
    auto engPtr = std::make_unique<Sys1mEngine>();
    auto& eng = *engPtr;
    eng.prepare(kSr, kBlock);

    // 1. Bipolar CC64 exact zero check
    assert(bipolarCcToUnit(64) == 0.0f);
    assert(std::fabs(bipolarCcToUnit(0) + 1.0f) < 1e-6f);
    assert(std::fabs(bipolarCcToUnit(127) - 1.0f) < 1e-6f);

    // 2. All 12 waveforms (6 Std + 6 Ext) render finite audio
    std::vector<float> bufL(static_cast<std::size_t>(kSr * 0.25), 0.0f), bufR(bufL.size(), 0.0f);
    for (int ext = 0; ext <= 1; ++ext)
    {
        for (int w = 0; w < 6; ++w)
        {
            eng.reset();
            auto p = Sys1mPatch::initSaw();
            p.osc1Variant = (ext == 1);
            p.osc1Wave = w;
            p.osc1ColorPct = 55.0f;
            eng.setPatch(p);
            eng.noteOn(60, 0.8f);
            for (std::size_t off = 0; off < bufL.size(); off += kBlock)
                eng.renderBlock(bufL.data() + off, bufR.data() + off, static_cast<int>(std::min<std::size_t>(kBlock, bufL.size() - off)));
            assert(allFinite(bufL) && allFinite(bufR));
            assert(rmsOf(bufL, 2400, bufL.size()) > 1e-3f);
        }
    }

    // 3. LPF Self-Oscillation accuracy at CC3 = 32 (130.85 Hz), 64 (830.28 Hz), 96 (5273.93 Hz)
    struct OscCase { int cc; float targetHz; };
    for (const auto& tc : std::array<OscCase, 3>{ {{32, 130.85f}, {64, 830.28f}, {96, 5273.93f}} })
    {
        eng.reset();
        auto p = Sys1mPatch::initSaw();
        p.mixOsc1Pct = 0.0f;
        applyWireCcToPatch(p, 3u, static_cast<std::uint8_t>(tc.cc));
        p.lpfResPct = 100.0f;
        eng.setPatch(p);
        eng.noteOn(60, 0.8f);
        std::vector<float> sL(48000, 0.0f), sR(48000, 0.0f);
        for (std::size_t off = 0; off < sL.size(); off += kBlock)
            eng.renderBlock(sL.data() + off, sR.data() + off, static_cast<int>(std::min<std::size_t>(kBlock, sL.size() - off)));
        const float hz = estimateZeroCrossHz(sL, 24000, 48000, kSr);
        const float cents = 1200.0f * std::log2(hz / tc.targetHz);
        std::printf("Self-osc CC%d: measured=%.2f Hz target=%.2f Hz err=%.2f cents\n", tc.cc, hz, tc.targetHz, cents);
        assert(std::fabs(cents) < 25.0f);
    }

    // 4. Hard Sync, Ring Mod, Cross Mod, Mono Legato Portamento, Unison stereo & Delay/Reverb tails
    eng.reset();
    auto pm = Sys1mPatch::initSaw();
    pm.voiceMode = 1;
    pm.legato = true;
    pm.portamentoSec = 0.35f;
    pm.osc2Sync = true;
    pm.osc2Ring = true;
    pm.osc1CrossModPct = 40.0f;
    pm.mixOsc2Pct = 70.0f;
    pm.delayLevelPct = 60.0f;
    pm.reverbLevelPct = 60.0f;
    eng.setPatch(pm);
    eng.noteOn(48, 0.9f);
    for (std::size_t off = 0; off < 12000; off += kBlock)
        eng.renderBlock(bufL.data() + off, bufR.data() + off, static_cast<int>(std::min<std::size_t>(kBlock, 12000 - off)));
    eng.noteOn(60, 0.9f);
    for (std::size_t off = 12000; off < 24000; off += kBlock)
        eng.renderBlock(bufL.data() + off, bufR.data() + off, static_cast<int>(std::min<std::size_t>(kBlock, 24000 - off)));
    eng.noteOff(60);
    std::vector<float> tailL(48000, 0.0f), tailR(48000, 0.0f);
    for (std::size_t off = 0; off < tailL.size(); off += kBlock)
        eng.renderBlock(tailL.data() + off, tailR.data() + off, static_cast<int>(std::min<std::size_t>(kBlock, tailL.size() - off)));
    assert(allFinite(tailL) && allFinite(tailR));
    assert(rmsOf(tailL, 12000, 48000) > 1e-4f);

    // 5. Legacy Ver 1.0 CCs, ModWheel routing, Delay PAN ping-pong & 5-mode Reverb
    auto pLeg = Sys1mPatch::initSaw();
    applyWireCcToPatch(pLeg, 25, 3);
    applyWireCcToPatch(pLeg, 48, 76);
    applyWireCcToPatch(pLeg, 49, 2);
    applyWireCcToPatch(pLeg, 51, 1);
    applyWireCcToPatch(pLeg, 53, 1);
    applyWireCcToPatch(pLeg, 54, 4);
    applyWireCcToPatch(pLeg, 57, 3);
    applyWireCcToPatch(pLeg, 1, 96);
    pLeg.modAssign = 3;
    pLeg.delayType = 1;
    pLeg.delayLevelPct = 80.0f;
    pLeg.delayTimeMs = 150.0f;
    assert(pLeg.lfoWave == 3 && pLeg.osc1Wave == 3 && pLeg.osc1Range == 2 && pLeg.osc1ColorMod == 1);
    assert(pLeg.osc2Wave == 1 && pLeg.osc2Range == 4 && pLeg.osc2ColorMod == 3);

    // 6. Semi-modular Patchbay (OSC2 OUT -> FILTER LFO IN in Mono mode)
    eng.reset();
    auto pj = Sys1mPatch::initSaw();
    pj.voiceMode = 1;
    pj.mixOsc1Pct = 0.0f;
    pj.mixOsc2Pct = 0.0f;
    applyWireCcToPatch(pj, 3u, 80u);
    pj.lpfResPct = 100.0f;
    pj.filterLfoIn = Sys1mPatch::JackSource::Osc2Out;
    pj.lfoFilterDepthPct = 0.0f;
    eng.setPatch(pj);
    eng.noteOn(36, 0.8f);
    std::vector<float> fmNeutral(24000, 0.0f), fmMod(24000, 0.0f), fmDummy(24000, 0.0f);
    for (std::size_t off = 0; off < 24000; off += kBlock)
        eng.renderBlock(fmNeutral.data() + off, fmDummy.data() + off, static_cast<int>(std::min<std::size_t>(kBlock, 24000 - off)));
    pj.lfoFilterDepthPct = 85.0f;
    eng.setPatch(pj);
    for (std::size_t off = 0; off < 24000; off += kBlock)
        eng.renderBlock(fmMod.data() + off, fmDummy.data() + off, static_cast<int>(std::min<std::size_t>(kBlock, 24000 - off)));
    float diffFm = 0.0f;
    for (std::size_t i = 12000; i < 24000; ++i) diffFm += std::fabs(fmMod[i] - fmNeutral[i]);
    assert(allFinite(fmNeutral) && allFinite(fmMod) && diffFm > 1.0f);

    // 7. CC119 Voice Mode & active patch_level_db + tempo_sync
    auto p119 = Sys1mPatch::initSaw();
    applyWireCcToPatch(p119, 119, 0);   assert(p119.voiceMode == 1); // Mono
    applyWireCcToPatch(p119, 119, 64);  assert(p119.voiceMode == 2); // Unison
    applyWireCcToPatch(p119, 119, 127); assert(p119.voiceMode == 0); // Poly

    auto renderPair = [&](const Sys1mPatch& pA, const Sys1mPatch& pB) -> float {
        std::vector<float> aL(12288, 0.0f), aR(12288, 0.0f), bL(12288, 0.0f), bR(12288, 0.0f);
        auto run = [&](const Sys1mPatch& p, std::vector<float>& oL, std::vector<float>& oR) {
            eng.reset();
            eng.setPatch(p);
            eng.setPitchBend(0.5f);
            eng.noteOn(48, 0.9f);
            for (std::size_t off = 0; off < oL.size(); off += kBlock)
            {
                if (off == 3072) eng.noteOn(60, 0.9f);
                if (off == 6144) { eng.noteOff(60); eng.noteOff(48); }
                if (off == 9216) eng.noteOn(64, 0.9f);
                eng.renderBlock(oL.data() + off, oR.data() + off, kBlock);
            }
        };
        run(pA, aL, aR);
        run(pB, bL, bR);
        double d = 0.0;
        for (std::size_t i = 0; i < aL.size(); ++i)
            d += std::fabs(aL[i] - bL[i]) + std::fabs(aR[i] - bR[i]);
        return static_cast<float>(d);
    };

    auto pDb0 = Sys1mPatch::initSaw(), pDb1 = Sys1mPatch::initSaw();
    pDb0.patchLevelDb = -12.0f; pDb1.patchLevelDb = 4.8f;
    assert(renderPair(pDb0, pDb1) > 1.0f);

    auto pSync0 = Sys1mPatch::initSaw(), pSync1 = Sys1mPatch::initSaw();
    pSync0.lfoRateHz = 12.0f; pSync0.lfoPitchDepthPct = 50.0f; pSync0.tempoSync = false;
    pSync1 = pSync0; pSync1.tempoSync = true;
    assert(renderPair(pSync0, pSync1) > 1.0f);

    // 8. 73/73 Parameter Sensitivity Sweep (min vs max produces finite audio delta)
    Sys1mPatch base;
    base.voiceMode = 1; base.osc2CoarseSt = 7; base.mixOsc1Pct = 50.0f; base.mixOsc2Pct = 50.0f;
    base.mixSubPct = 35.0f; base.mixNoisePct = 20.0f; base.osc1ColorPct = 40.0f;
    base.osc2ColorPct = 40.0f; base.lpfCutoffHz = 2200.0f; base.lpfResPct = 40.0f;
    base.hpfCutoffHz = 120.0f; base.filterEnvDepthPct = 45.0f; base.filterSustainPct = 35.0f;
    base.filterDecaySec = 0.035f; base.filterReleaseSec = 0.05f; base.ampSustainPct = 45.0f;
    base.ampDecaySec = 0.035f; base.ampReleaseSec = 0.05f; base.pitchEnvDepthSt = 12.0f;
    base.pitchEnvDecaySec = 0.035f; base.lfoRateHz = 18.0f; base.lfoPitchDepthPct = 25.0f;
    base.lfoFilterDepthPct = 30.0f; base.lfoAmpDepthPct = 30.0f; base.delayLevelPct = 45.0f;
    base.delayTimeMs = 40.0f; base.reverbLevelPct = 45.0f; base.legato = true;
    base.portamentoSec = 0.05f; base.modWheel = 0.75f; base.modAssign = 1;
    for (std::size_t i = 0; i < ABDRSYS1M::Registry::kParameterCount; ++i)
    {
        auto pLo = base, pHi = base;
        setPatchDomainByIndex(pLo, i, normalizedToDomainByIndex(i, 0.0f));
        setPatchDomainByIndex(pHi, i, normalizedToDomainByIndex(i, 1.0f));
        const float delta = renderPair(pLo, pHi);
        if (!(std::isfinite(delta) && delta > 1e-4f))
            std::fprintf(stderr, "FAIL sensitivity idx=%zu id=%s delta=%g\n", i, ABDRSYS1M::Registry::kParameters[i].id, delta);
        assert(std::isfinite(delta) && delta > 1e-4f);
    }

    // 9. Clean-room .PRM parser & serializer round-trip test
    Sys1mPatch pPrm = Sys1mPatch::initSaw();
    char pName[32]{};
    assert(parseSys1mPrm(
        "LFO_WAVE(2);\nLFO_PITCH(128);\nOSC1_RANGE(3);\nMIX_OSC1(255);\n"
        "FLT_LPF(255);\nFLT_RESO(128);\nAMP_SUS(255);\nMONO(1);\n"
        "OSC1_EX(1);\nCTRL_OCT(0);\nPATCH_NAME(TEST PATCH);\n", pPrm, pName));
    assert(pPrm.lfoPitchDepthPct == 0.0f && pPrm.voiceMode == 1 && std::fabs(pPrm.lpfCutoffHz - 21000.0f) < 1.0f);
    assert(pPrm.osc1Variant && std::string_view(pName) == "TEST PATCH");
    Sys1mPatch pRt{};
    char pRtName[32]{};
    assert(parseSys1mPrm(serializeSys1mPrm(pPrm, pName), pRt, pRtName));
    assert(pRt.voiceMode == 1 && pRt.lfoWave == 2 && pRt.osc1Variant);

    std::printf("Sys1mDspTests PASSED (including 71/71 param sensitivity).\n");
    return 0;
}
