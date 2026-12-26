#pragma once
// Sys1mParamBridge.h — Thin PluginWrapper ParamDescriptor & CDD v2.0 snapshot bridge (0 manual switch(idx)).

#include "Dsp/Sys1mCddBridge.h"
#include "Dsp/Sys1mPatch.h"
#include <SynthEngines/Sys1m/Sys1mRegistry.gen.h>
#include "PluginWrapper/IPluginEngine.h"

#include <array>
#include <cstddef>
#include <cstdint>

namespace abd::sys1m::plugin
{

namespace detail
{
inline constexpr const char* kWaveChoices[6]     = { "SAW", "SQUARE", "TRI", "SUPERSAW", "SUPERSQR", "SUPERTRI" };
inline constexpr const char* kBankChoices[2]     = { "Standard", "Extended" };
inline constexpr const char* kRangeChoices[6]    = { "64'", "32'", "16'", "8'", "4'", "2'" };
inline constexpr const char* kOsc1ModChoices[6]  = { "MAN", "LFO", "P.ENV", "F.ENV", "A.ENV", "SUB" };
inline constexpr const char* kOsc2ModChoices[6]  = { "MAN", "LFO", "P.ENV", "F.ENV", "A.ENV", "OSC1" };
inline constexpr const char* kOffOnChoices[2]    = { "Off", "On" };
inline constexpr const char* kSubChoices[2]      = { "-2 Oct", "-1 Oct" };
inline constexpr const char* kNoiseChoices[2]    = { "Pink", "White" };
inline constexpr const char* kSlopeChoices[2]    = { "-24 dB", "-12 dB" };
inline constexpr const char* kLfoWaveChoices[6]  = { "SINE", "TRI", "SAW", "SQUARE", "S&H", "CHAOS" };
inline constexpr const char* kDlyTypeChoices[3]  = { "Single", "Pan", "Stereo" };
inline constexpr const char* kRevTypeChoices[5]  = { "Ambience", "Room", "Hall 1", "Hall 2", "Plate" };
inline constexpr const char* kVoiceChoices[3]    = { "Poly", "Mono", "Unison" };
inline constexpr const char* kModAsgnChoices[7]  = { "LPF Cutoff", "HPF Cutoff", "LPF Reso", "OSC1 Color", "Portamento", "Crusher", "Cross Mod" };
inline constexpr const char* kJackChoices[9]     = { "Normalled", "OSC 1 OUT", "OSC 2 OUT", "MIX OUT", "LFO OUT", "P.ENV OUT", "F.ENV OUT", "A.ENV OUT", "MAIN OUT" };

inline void populateChoices(std::size_t idx, abd::plugin::ParamDescriptor& d) noexcept
{
    switch (idx)
    {
    case 0: case 6: d.choices = kWaveChoices; d.choiceCount = 6; break;
    case 1: case 7: d.choices = kBankChoices; d.choiceCount = 2; break;
    case 2: case 8: d.choices = kRangeChoices; d.choiceCount = 6; break;
    case 5:  d.choices = kOsc1ModChoices; d.choiceCount = 6; break;
    case 11: d.choices = kOsc2ModChoices; d.choiceCount = 6; break;
    case 12: case 13: case 44: case 58: case 59: d.choices = kOffOnChoices; d.choiceCount = 2; break;
    case 19: d.choices = kSubChoices; d.choiceCount = 2; break;
    case 20: d.choices = kNoiseChoices; d.choiceCount = 2; break;
    case 24: d.choices = kSlopeChoices; d.choiceCount = 2; break;
    case 38: d.choices = kLfoWaveChoices; d.choiceCount = 6; break;
    case 51: d.choices = kDlyTypeChoices; d.choiceCount = 3; break;
    case 53: d.choices = kRevTypeChoices; d.choiceCount = 5; break;
    case 60: d.choices = kVoiceChoices; d.choiceCount = 3; break;
    case 62: d.choices = kModAsgnChoices; d.choiceCount = 7; break;
    default:
        if (idx >= 64 && idx <= 70) { d.choices = kJackChoices; d.choiceCount = 9; }
        break;
    }
}

inline const char* unitForIndex(std::size_t idx) noexcept
{
    switch (idx)
    {
    case 3: case 4: case 9: case 15: case 16: case 17: case 18: case 22: case 25: case 26:
    case 29: case 36: case 41: case 42: case 43: case 45: case 46: case 47: case 49: case 55:
        return "%";
    case 10: return "cents";
    case 14: case 31: case 61: case 63: return "st";
    case 21: case 23: case 39: case 52: return "Hz";
    case 27: case 28: case 30: case 32: case 33: case 34: case 35: case 37: case 40: case 57:
        return "s";
    case 48: case 54: return "ms";
    case 50: return "dB";
    case 56: return "pan";
    default: return "";
    }
}
} // namespace detail

inline void initParamDescriptors(
    std::array<abd::plugin::ParamDescriptor, ABDRSYS1M::Registry::kParameterCount>& descs) noexcept
{
    for (std::size_t i = 0; i < ABDRSYS1M::Registry::kParameterCount; ++i)
    {
        const auto& s = ABDRSYS1M::Registry::kParameters[i];
        std::uint32_t flags = abd::plugin::kParamAutomatable;
        if (s.valueType == 3u) flags |= abd::plugin::kParamBoolean;
        else if (s.isDiscrete) flags |= abd::plugin::kParamStepped;
        descs[i] = {
            ABDRSYS1M::Registry::kStableClapIds[i], s.id, s.name, s.group, s.minValue, s.maxValue, s.defaultValue, flags,
            detail::unitForIndex(i), nullptr, 0u
        };
        detail::populateChoices(i, descs[i]);
    }
}

inline void patchToHostArray(
    const dsp::Sys1mPatch& p,
    std::array<float, ABDRSYS1M::Registry::kParameterCount>& out) noexcept
{
    for (std::size_t i = 0; i < ABDRSYS1M::Registry::kParameterCount; ++i)
        out[i] = dsp::getPatchDomainByIndex(p, i);
}

inline void hostArrayToPatch(
    const std::array<float, ABDRSYS1M::Registry::kParameterCount>& in,
    dsp::Sys1mPatch& p) noexcept
{
    for (std::size_t i = 0; i < ABDRSYS1M::Registry::kParameterCount; ++i)
        dsp::setPatchDomainByIndex(p, i, in[i]);
}

} // namespace abd::sys1m::plugin
