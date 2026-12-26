#pragma once
// Sys1mBankCodec.h — Real stored-ZIP .abdbank v2 (patches/bank.json) & .PRM parser (Native + WASM).

#include "Dsp/Sys1mCddBridge.h"
#include "Dsp/Sys1mPatch.h"
#include "Dsp/Sys1mPrmLoader.h"
#include "PluginWrapper/AudioPatchMailbox.h"
#include "SynthCore/MiniJsonParser.h"

#include <algorithm>
#include <array>
#include <cstdint>
#include <cstring>
#include <string>
#include <string_view>

namespace abd::sys1m::plugin
{

inline constexpr std::size_t kMaxMountedBankPresets = 128;

struct MountedBankPreset
{
    std::array<char, 64> name {};
    int categoryId { 0 };
    dsp::Sys1mPatch patch {};
};

struct MountedBankData
{
    std::array<MountedBankPreset, kMaxMountedBankPresets> presets {};
    std::size_t count { 0u };
};

namespace bank_detail
{
[[nodiscard]] inline std::uint16_t rd16(const std::uint8_t* p) noexcept
{ return static_cast<std::uint16_t>(p[0]) | (static_cast<std::uint16_t>(p[1]) << 8); }

[[nodiscard]] inline std::uint32_t rd32(const std::uint8_t* p) noexcept
{
    return static_cast<std::uint32_t>(p[0]) | (static_cast<std::uint32_t>(p[1]) << 8)
         | (static_cast<std::uint32_t>(p[2]) << 16) | (static_cast<std::uint32_t>(p[3]) << 24);
}

[[nodiscard]] inline std::string_view extractZipStoredEntry(const std::uint8_t* data, std::size_t size, std::string_view targetName) noexcept
{
    if (!data || size < 30u) return {};
    std::size_t off = 0u;
    while (off + 30u <= size)
    {
        if (rd32(data + off) != 0x04034B50u) break;
        const std::uint16_t method = rd16(data + off + 8);
        const std::uint32_t compSize = rd32(data + off + 18);
        const std::uint16_t nameLen = rd16(data + off + 26);
        const std::uint16_t extraLen = rd16(data + off + 28);
        const std::size_t hdrEnd = off + 30u + nameLen + extraLen;
        if (hdrEnd > size || compSize > size - hdrEnd) break;
        const std::string_view name(reinterpret_cast<const char*>(data + off + 30u), nameLen);
        if (name == targetName && method == 0u)
            return std::string_view(reinterpret_cast<const char*>(data + hdrEnd), compSize);
        off = hdrEnd + compSize;
    }
    return {};
}

inline void parsePresetObject(const abd::synth::json::JsonValue& obj, MountedBankPreset& dst) noexcept
{
    dst.patch = dsp::Sys1mPatch::initSaw();
    const std::string nm = obj.getString("name", "Preset");
    abd::plugin::copyFixedSynthName(dst.name.data(), dst.name.size(), nm.c_str());
    dst.categoryId = obj.getInt("categoryId", 0);
    const auto* params = obj.find("params");
    if (!params || !params->isObject()) return;
    for (const auto& kv : params->objVal)
    {
        const int idx = dsp::findParamIndexById(kv.first);
        if (idx < 0) continue;
        if (kv.second.isNumber())
            dsp::setPatchDomainByIndex(dst.patch, static_cast<std::size_t>(idx), static_cast<float>(kv.second.numVal));
        else if (kv.second.isBool())
            dsp::setPatchDomainByIndex(dst.patch, static_cast<std::size_t>(idx), kv.second.boolVal ? 1.0f : 0.0f);
    }
}
} // namespace bank_detail

[[nodiscard]] inline bool parseSys1mBankBytes(const void* rawData, std::size_t sizeBytes, MountedBankData& outBank) noexcept
{
    outBank.count = 0u;
    if (!rawData || sizeBytes < 16u) return false;
    const auto* bytes = static_cast<const std::uint8_t*>(rawData);

    // 1. Stored ZIP .abdbank v2 (`patches/bank.json`)
    if (sizeBytes >= 30u && bytes[0] == 'P' && bytes[1] == 'K')
    {
        const auto bankJson = bank_detail::extractZipStoredEntry(bytes, sizeBytes, "patches/bank.json");
        if (bankJson.empty()) return false;
        abd::synth::json::JsonValue root;
        abd::synth::json::Parser parser(bankJson);
        if (!parser.parse(root) || root.type != abd::synth::json::JsonValue::Type::Object) return false;
        const auto* arr = root.find("presets");
        if (!arr || !arr->isArray() || arr->arrVal.empty()) return false;
        for (const auto& item : arr->arrVal)
        {
            if (outBank.count >= kMaxMountedBankPresets) break;
            if (!item.isObject()) continue;
            bank_detail::parsePresetObject(item, outBank.presets[outBank.count++]);
        }
        return outBank.count > 0u;
    }

    // 2. Single-patch ASCII .PRM fallback
    const std::string_view txt(reinterpret_cast<const char*>(bytes), sizeBytes);
    dsp::Sys1mPatch p = dsp::Sys1mPatch::initSaw();
    char nm[32] {};
    if (dsp::parseSys1mPrm(txt, p, nm))
    {
        outBank.presets[0].patch = p;
        outBank.presets[0].categoryId = 0;
        abd::plugin::copyFixedSynthName(outBank.presets[0].name.data(), outBank.presets[0].name.size(), nm[0] ? nm : "Imported PRM");
        outBank.count = 1u;
        return true;
    }
    return false;
}

} // namespace abd::sys1m::plugin
