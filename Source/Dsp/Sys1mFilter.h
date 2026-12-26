#pragma once
// Sys1mFilter.h — Series 2-pole TPT HPF + 2x-oversampled 4-pole ZDF/TPT OTA Ladder LPF (-24/-12 dB).
// Implements abd::dsp::SampleFilterNode (0% JUCE, 0 heap, WASM-safe).

#include "Sys1mCurves.h"

#include <DspCore/DspMath.h>
#include <DspCore/LegoConcepts.h>
#include <SynthCore/EngineTypes.h>

#include <algorithm>
#include <cmath>

namespace abd::sys1m::dsp
{

class Sys1mFilter
{
public:
    void prepare(abd::synth::PhaseReal sampleRate, int /*maxBlockSize*/ = 256) noexcept
    {
        sampleRate_ = (sampleRate > static_cast<abd::synth::PhaseReal>(1000.0))
                          ? sampleRate : static_cast<abd::synth::PhaseReal>(48000.0);
        reset();
    }

    void reset() noexcept
    {
        hpIc1_ = hpIc2_ = 0.0f;
        s1_ = s2_ = s3_ = s4_ = 0.0f;
    }

    void setTopology(float hpfHz, bool lpf12dB) noexcept
    {
        hpfHz_ = std::clamp(hpfHz, 10.0f, 12000.0f);
        lpf12dB_ = lpf12dB;
    }

    [[nodiscard]] float processSample(float input, float cutoffHz, float res01) noexcept
    {
        // 1. 2-pole TPT SVF High-Pass Filter (active when hpfHz_ > 15 Hz)
        float x = input;
        if (hpfHz_ > 15.0f)
        {
            const float wc = std::min(0.45f, static_cast<float>(hpfHz_ / sampleRate_));
            const float g = std::tan(kPi * wc);
            const float k = 1.41421356f;
            const float a1 = 1.0f / (1.0f + g * (g + k));
            const float a2 = g * a1;
            const float a3 = g * a2;
            const float v3 = x - hpIc2_;
            const float v1 = a1 * hpIc1_ + a2 * v3;
            const float v2 = hpIc2_ + a2 * hpIc1_ + a3 * v3;
            hpIc1_ = abd::dsp::flushDenorm(2.0f * v1 - hpIc1_);
            hpIc2_ = abd::dsp::flushDenorm(2.0f * v2 - hpIc2_);
            x = x - k * v1 - v2;
        }

        // 2. 2x internally oversampled 4-pole ZDF/TPT OTA Ladder Low-Pass Filter
        const float sr2x = static_cast<float>(sampleRate_ * 2.0);
        const float fc = std::clamp(cutoffHz, 18.0f, 0.44f * sr2x);
        const float g = std::tan(kPi * fc / sr2x);
        const float G = g / (1.0f + g);
        const float G2 = G * G;
        const float G3 = G2 * G;
        const float G4 = G2 * G2;

        const float r = std::clamp(res01, 0.0f, 1.0f);
        // Resonance k=4.0 is the theoretical 4-pole self-oscillation threshold;
        // scaling up to 4.35 ensures clean self-oscillation across 50 Hz .. 17 kHz.
        const float k = (r < 0.85f) ? (r / 0.85f) * 3.75f : (3.75f + ((r - 0.85f) / 0.15f) * 0.60f);
        const float seed = (r > 0.96f) ? 2.0e-6f : 0.0f;

        float out = 0.0f;
        for (int os = 0; os < 2; ++os)
        {
            const float xIn = x + seed;
            const float S = G3 * s1_ + G2 * s2_ + G * s3_ + s4_;
            const float u = (xIn - k * S) / (1.0f + k * G4);
            // Soft OTA saturation keeps self-oscillation amplitude clean (~-11 dBFS, low THD)
            const float uSat = 1.6f * abd::dsp::tanh(u * 0.625f);

            const float v1 = (uSat - s1_) * G;
            const float y1 = v1 + s1_;
            s1_ = abd::dsp::flushDenorm(y1 + v1);

            const float v2 = (y1 - s2_) * G;
            const float y2 = v2 + s2_;
            s2_ = abd::dsp::flushDenorm(y2 + v2);

            const float v3 = (y2 - s3_) * G;
            const float y3 = v3 + s3_;
            s3_ = abd::dsp::flushDenorm(y3 + v3);

            const float v4 = (y3 - s4_) * G;
            const float y4 = v4 + s4_;
            s4_ = abd::dsp::flushDenorm(y4 + v4);

            out = lpf12dB_ ? y2 : y4;
        }
        return out;
    }

private:
    abd::synth::PhaseReal sampleRate_{48000.0};
    float hpfHz_{10.0f};
    bool lpf12dB_{false};
    float hpIc1_{0.0f};
    float hpIc2_{0.0f};
    float s1_{0.0f};
    float s2_{0.0f};
    float s3_{0.0f};
    float s4_{0.0f};
};

static_assert(abd::dsp::SampleFilterNode<Sys1mFilter>);

} // namespace abd::sys1m::dsp
