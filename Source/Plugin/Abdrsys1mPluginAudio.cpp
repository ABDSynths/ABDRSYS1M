// Abdrsys1mPluginAudio.cpp — Real-time audio thread paths (0 mutex, 0 heap, FTZ/DAZ, tail-preserving bypass).

#include "Abdrsys1mPluginAdapter.h"
#include "Dsp/Sys1mCddBridge.h"
#include "Sys1mParamBridge.h"

#include <DspCore/DspCore.h>

#include <algorithm>
#include <cmath>
#include <cstring>

namespace abd::sys1m::plugin
{

void Abdrsys1mPluginEngine::noteOn(int n, float v, float) noexcept
{
    (void)uiQueue_.push({ abd::plugin::SynthUiCommand::Type::NoteOn, std::clamp(n, 0, 127), std::clamp(v, 0.0f, 1.0f), 0.0f });
}

void Abdrsys1mPluginEngine::noteOff(int n) noexcept
{
    (void)uiQueue_.push({ abd::plugin::SynthUiCommand::Type::NoteOff, std::clamp(n, 0, 127), 0.0f, 0.0f });
}

void Abdrsys1mPluginEngine::allNotesOff() noexcept
{
    (void)uiQueue_.push({ abd::plugin::SynthUiCommand::Type::AllNotesOff, 0, 0.0f, 0.0f });
}

void Abdrsys1mPluginEngine::setSustainPedal(bool down) noexcept
{
    (void)uiQueue_.push({ abd::plugin::SynthUiCommand::Type::Sustain, down ? 1 : 0, 0.0f, 0.0f });
}

void Abdrsys1mPluginEngine::handleRawMidi(const std::uint8_t* data, std::size_t size) noexcept
{
    if (!data || size == 0u) return;
    abd::plugin::SynthRawMidiChunk c {};
    c.size = static_cast<std::uint16_t>(std::min(size, sizeof(c.bytes)));
    std::memcpy(c.bytes, data, c.size);
    (void)rawMidiQueue_.push(c);
}

void Abdrsys1mPluginEngine::setTransportContext(const abd::engines::EngineTransportContext& ctx) noexcept
{
    if (std::isfinite(ctx.bpm) && ctx.bpm >= 20.0 && ctx.bpm <= 300.0)
        hostBpm_.store(static_cast<float>(ctx.bpm), std::memory_order_relaxed);
}

bool Abdrsys1mPluginEngine::renderBlock(float* outL, float* outR, int numSamples) noexcept
{
    if (!outL || numSamples <= 0) return false;
    const abd::dsp::ScopedNoDenormals noDenormals;
    float* right = outR ? outR : outL;

    if (mailbox_.tryConsumeForAudio(audioSnap_))
    {
        engine_.setPatch(audioSnap_.patch);
        appliedAudioParams_ = audioSnap_.hostParams;
    }

    // Consume sample-accurate parameter updates staged via setParamByIndex() (CLAP / DAW automation)
    for (std::size_t i = 0; i < kParamCount; ++i)
    {
        const float v = paramStore_.getSlot(i);
        if (v != appliedAudioParams_[i])
        {
            appliedAudioParams_[i] = v;
            dsp::setPatchDomainByIndex(engine_.patch(), i, v);
        }
    }
    engine_.patch().tempoBpm = hostBpm_.load(std::memory_order_relaxed);

    abd::plugin::SynthUiCommand cmd {};
    while (uiQueue_.pop(cmd))
    {
        if (cmd.type == abd::plugin::SynthUiCommand::Type::NoteOn) engine_.noteOn(cmd.a, cmd.b);
        else if (cmd.type == abd::plugin::SynthUiCommand::Type::NoteOff) engine_.noteOff(cmd.a);
        else if (cmd.type == abd::plugin::SynthUiCommand::Type::AllNotesOff) engine_.allNotesOff();
        else if (cmd.type == abd::plugin::SynthUiCommand::Type::Sustain) engine_.setSustainPedal(cmd.a != 0);
    }

    abd::plugin::SynthRawMidiChunk chunk {};
    while (rawMidiQueue_.pop(chunk))
    {
        const std::uint8_t st = chunk.bytes[0] & 0xF0u;
        if (st == 0xC0u && chunk.size >= 2u)
        {
            (void)audioToControl_.push({ 2u, static_cast<std::uint16_t>(chunk.bytes[1] & 0x7Fu), 0.0f });
            continue;
        }
        if (st == 0xB0u && chunk.size >= 3u)
        {
            const std::uint8_t cc = chunk.bytes[1] & 0x7Fu;
            const std::uint8_t val = chunk.bytes[2] & 0x7Fu;
            if (cc == 64u) engine_.setSustainPedal(val >= 64u);
            else if (cc == 120u || cc == 123u) engine_.allNotesOff();
            else
            {
                const int changedIdx = dsp::applyWireCcToPatch(engine_.patch(), cc, val);
                if (changedIdx >= 0 && static_cast<std::size_t>(changedIdx) < kParamCount)
                {
                    const auto uIdx = static_cast<std::size_t>(changedIdx);
                    const float newVal = dsp::getPatchDomainByIndex(engine_.patch(), uIdx);
                    appliedAudioParams_[uIdx] = newVal;
                    (void)audioToControl_.push({ 1u, static_cast<std::uint16_t>(uIdx), newVal });
                }
            }
            continue;
        }
        engine_.handleMidiMessage(chunk.bytes, chunk.size);
    }

    engine_.renderBlock(outL, right, numSamples);
    const bool active = engine_.activeVoiceCount() > 0 || probe_.isEnabled();
    return telemetry_.processOutputAndCapture(outL, right, numSamples, probe_, engine_.activeVoiceCount(), active);
}

void Abdrsys1mPluginEngine::processBlockBypassed(float* outL, float* outR, int numSamples) noexcept
{
    if (!outL || numSamples <= 0) return;
    const abd::dsp::ScopedNoDenormals noDenormals;
    float* right = outR ? outR : outL;
    engine_.renderBypassedBlock(outL, right, numSamples);
    (void)telemetry_.processOutputAndCapture(outL, right, numSamples, probe_, 0, true);
}

} // namespace abd::sys1m::plugin
