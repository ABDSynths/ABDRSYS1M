// Abdrsys1mPluginAdapter.cpp — Control-thread lifecycle, AudioPatchMailbox publisher & State Envelope v2.

#include "Abdrsys1mPluginAdapter.h"
#include "Dsp/Sys1mCddBridge.h"
#include "Sys1mParamBridge.h"

#include <algorithm>
#include <cmath>

namespace abd::sys1m::plugin
{

Abdrsys1mPluginEngine::Abdrsys1mPluginEngine()
{
    initParamDescriptors(descriptors_);
    for (std::size_t i = 0; i < kParamCount; ++i)
    {
        const auto& d = descriptors_[i];
        (void)paramStore_.registerSlot(abd::synth::FlatParamSlotMeta {
            d.key, d.minValue, d.maxValue, d.defaultValue, (d.flags & (abd::plugin::kParamStepped | abd::plugin::kParamBoolean)) != 0u
        });
    }
    const auto& preset0 = dsp::getSys1mFactoryPresets()[0];
    controlSnap_.patch = preset0.patch;
    controlSnap_.presetIndex = 0;
    patchToHostArray(controlSnap_.patch, controlSnap_.hostParams);
    abd::plugin::copyFixedSynthName(controlSnap_.presetName.data(), controlSnap_.presetName.size(), preset0.name);
    currentPresetName_ = controlSnap_.presetName;
    for (std::size_t i = 0; i < kParamCount; ++i) paramStore_.setSlot(i, controlSnap_.hostParams[i]);
    audioSnap_ = controlSnap_;
    appliedAudioParams_ = controlSnap_.hostParams;
    engine_.setPatch(audioSnap_.patch);
    prepare(48000.0, 512);
}

void Abdrsys1mPluginEngine::prepare(double sampleRate, int maxBlockSize) noexcept
{
    std::lock_guard<std::mutex> lk(controlMutex_);
    sampleRate_ = (sampleRate > 1000.0) ? sampleRate : 48000.0;
    engine_.prepare(static_cast<abd::synth::PhaseReal>(sampleRate_), maxBlockSize);
    probe_.prepare(sampleRate_);
    telemetry_.reset();
    mailbox_.reset();
}

void Abdrsys1mPluginEngine::reset() noexcept
{
    std::lock_guard<std::mutex> lk(controlMutex_);
    engine_.reset();
    probe_.reset();
    telemetry_.reset();
}

void Abdrsys1mPluginEngine::drainAudioFeedbackLocked() const noexcept
{
    AudioToControlEvent ev {};
    while (audioToControl_.pop(ev))
    {
        if (ev.kind == 1u && ev.index < kParamCount)
        {
            controlSnap_.hostParams[ev.index] = ev.value;
            dsp::setPatchDomainByIndex(controlSnap_.patch, ev.index, ev.value);
            paramStore_.setSlot(ev.index, ev.value);
        }
        else if (ev.kind == 2u)
        {
            const bool useBank = bankMounted_.load(std::memory_order_relaxed) && mountedBank_.count > 0u;
            const int total = useBank ? static_cast<int>(mountedBank_.count)
                                      : static_cast<int>(dsp::getSys1mFactoryPresets().size());
            const int idx = std::clamp(static_cast<int>(ev.index), 0, std::max(0, total - 1));
            controlSnap_.presetIndex = idx;
            controlSnap_.patch = useBank ? mountedBank_.presets[static_cast<std::size_t>(idx)].patch
                                         : dsp::getSys1mFactoryPresets()[static_cast<std::size_t>(idx)].patch;
            const char* nm = useBank ? mountedBank_.presets[static_cast<std::size_t>(idx)].name.data()
                                     : dsp::getSys1mFactoryPresets()[static_cast<std::size_t>(idx)].name;
            patchToHostArray(controlSnap_.patch, controlSnap_.hostParams);
            abd::plugin::copyFixedSynthName(controlSnap_.presetName.data(), controlSnap_.presetName.size(), nm);
            currentPresetName_ = controlSnap_.presetName;
            for (std::size_t i = 0; i < kParamCount; ++i) paramStore_.setSlot(i, controlSnap_.hostParams[i]);
            const_cast<Abdrsys1mPluginEngine*>(this)->mailbox_.publishFromControl(controlSnap_);
        }
    }
}

void Abdrsys1mPluginEngine::publishControlSnapshotLocked(const dsp::Sys1mPatch& p, const char* name, int presetIdx) noexcept
{
    controlSnap_.patch = p;
    controlSnap_.presetIndex = presetIdx;
    patchToHostArray(p, controlSnap_.hostParams);
    abd::plugin::copyFixedSynthName(controlSnap_.presetName.data(), controlSnap_.presetName.size(), name ? name : "Init ACB Saw");
    currentPresetName_ = controlSnap_.presetName;
    for (std::size_t i = 0; i < kParamCount; ++i) paramStore_.setSlot(i, controlSnap_.hostParams[i]);
    mailbox_.publishFromControl(controlSnap_);
}

int Abdrsys1mPluginEngine::getFactoryPresetCount() const noexcept
{
    std::lock_guard<std::mutex> lk(controlMutex_);
    if (bankMounted_.load(std::memory_order_relaxed) && mountedBank_.count > 0u)
        return static_cast<int>(mountedBank_.count);
    return static_cast<int>(dsp::getSys1mFactoryPresets().size());
}

const char* Abdrsys1mPluginEngine::getFactoryPresetName(int index) const noexcept
{
    std::lock_guard<std::mutex> lk(controlMutex_);
    if (bankMounted_.load(std::memory_order_relaxed) && mountedBank_.count > 0u)
    {
        if (index < 0 || index >= static_cast<int>(mountedBank_.count)) return "Init ACB Saw";
        return mountedBank_.presets[static_cast<std::size_t>(index)].name.data();
    }
    const auto& list = dsp::getSys1mFactoryPresets();
    if (index < 0 || index >= static_cast<int>(list.size())) return "Init ACB Saw";
    return list[static_cast<std::size_t>(index)].name;
}

int Abdrsys1mPluginEngine::getFactoryPresetCategory(int index) const noexcept
{
    std::lock_guard<std::mutex> lk(controlMutex_);
    if (bankMounted_.load(std::memory_order_relaxed) && mountedBank_.count > 0u)
    {
        if (index < 0 || index >= static_cast<int>(mountedBank_.count)) return 0;
        return mountedBank_.presets[static_cast<std::size_t>(index)].categoryId;
    }
    const auto& list = dsp::getSys1mFactoryPresets();
    if (index < 0 || index >= static_cast<int>(list.size())) return 0;
    return list[static_cast<std::size_t>(index)].categoryId;
}

const char* Abdrsys1mPluginEngine::getCurrentPresetName() const noexcept
{
    std::lock_guard<std::mutex> lk(controlMutex_);
    drainAudioFeedbackLocked();
    return currentPresetName_.data();
}

bool Abdrsys1mPluginEngine::loadFactoryPreset(int index) noexcept
{
    std::lock_guard<std::mutex> lk(controlMutex_);
    drainAudioFeedbackLocked();
    if (bankMounted_.load(std::memory_order_relaxed) && mountedBank_.count > 0u)
    {
        if (index < 0 || index >= static_cast<int>(mountedBank_.count)) return false;
        const auto& pre = mountedBank_.presets[static_cast<std::size_t>(index)];
        publishControlSnapshotLocked(pre.patch, pre.name.data(), index);
        return true;
    }
    const auto& list = dsp::getSys1mFactoryPresets();
    if (index < 0 || index >= static_cast<int>(list.size())) return false;
    const auto& pre = list[static_cast<std::size_t>(index)];
    publishControlSnapshotLocked(pre.patch, pre.name, index);
    return true;
}

void Abdrsys1mPluginEngine::setParamByIndex(std::uint32_t index, float plainValue) noexcept
{
    if (index >= kParamCount || !std::isfinite(plainValue)) return;
    const auto& d = descriptors_[index];
    float clamped = std::clamp(plainValue, d.minValue, d.maxValue);
    if ((d.flags & (abd::plugin::kParamStepped | abd::plugin::kParamBoolean)) != 0u)
        clamped = std::clamp(std::round(clamped), d.minValue, d.maxValue);
    paramStore_.setSlot(index, clamped);
}

float Abdrsys1mPluginEngine::getParamByIndex(std::uint32_t index) const noexcept
{
    if (index >= kParamCount) return 0.0f;
    std::lock_guard<std::mutex> lk(controlMutex_);
    drainAudioFeedbackLocked();
    return paramStore_.getSlot(index);
}

bool Abdrsys1mPluginEngine::setParamByKey(std::string_view key, float value) noexcept
{
    if (!std::isfinite(value)) return false;
    const int idx = dsp::findParamIndexById(key);
    if (idx < 0) return false;
    setParamByIndex(static_cast<std::uint32_t>(idx), value);
    return true;
}

bool Abdrsys1mPluginEngine::getParamByKey(std::string_view key, float& outValue) const noexcept
{
    const int idx = dsp::findParamIndexById(key);
    if (idx < 0) return false;
    outValue = getParamByIndex(static_cast<std::uint32_t>(idx));
    return true;
}

std::string Abdrsys1mPluginEngine::serializeStateJson() const
{
    {
        std::lock_guard<std::mutex> lk(controlMutex_);
        drainAudioFeedbackLocked();
    }
    return abd::plugin::serializeEngineStateJson(*this);
}

bool Abdrsys1mPluginEngine::deserializeStateJson(std::string_view jsonText)
{
    const bool ok = abd::plugin::deserializeEngineStateJson(*this, jsonText);
    if (ok)
    {
        std::lock_guard<std::mutex> lk(controlMutex_);
        for (std::size_t i = 0; i < kParamCount; ++i)
        {
            controlSnap_.hostParams[i] = paramStore_.getSlot(i);
            dsp::setPatchDomainByIndex(controlSnap_.patch, i, controlSnap_.hostParams[i]);
        }
        mailbox_.publishFromControl(controlSnap_);
    }
    return ok;
}

} // namespace abd::sys1m::plugin

namespace abd::plugin
{
const PluginDescriptor& getPluginDescriptor()
{
    static const PluginDescriptor kDesc {
        "com.abdsynths.abdrsys1m", "ABDRSYS1M", "ABD Synths",
        "https://github.com/ABDSynths/ABDRSYS1M", "0.1.1",
        "Roland SYSTEM-1m ACB Semi-Modular Synthesizer", 'RSY1', 1280, 820, true, true, 0u
    };
    return kDesc;
}
std::unique_ptr<IPluginEngine> createPluginEngine()
{ return std::make_unique<abd::sys1m::plugin::Abdrsys1mPluginEngine>(); }
} // namespace abd::plugin
