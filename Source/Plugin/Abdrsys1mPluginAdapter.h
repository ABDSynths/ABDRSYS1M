#pragma once
// Abdrsys1mPluginAdapter.h — Zero-JUCE RT-safe IPluginEngine adapter (AudioPatchMailbox + FlatParamStore).

#include "DiagnosticProbe/DiagnosticSignalProbe.h"
#include "Dsp/Sys1mEngine.h"
#include "Dsp/Sys1mFactoryPresets.h"
#include <SynthEngines/Sys1m/Sys1mRegistry.gen.h>
#include "PluginWrapper/AudioPatchMailbox.h"
#include "PluginWrapper/PluginEngineBase.h"
#include "PluginWrapper/SpscQueue.h"
#include "PluginWrapper/StandaloneSynthCommands.h"
#include "PluginWrapper/StandaloneSynthTelemetry.h"
#include "Sys1mBankCodec.h"
#include "SynthCore/FlatParamStore.h"

#include <array>
#include <atomic>
#include <cstdint>
#include <mutex>
#include <string>
#include <string_view>
#include <type_traits>

namespace abd::sys1m::plugin
{

struct Sys1mSnapshot
{
    dsp::Sys1mPatch patch {};
    std::array<float, ABDRSYS1M::Registry::kParameterCount> hostParams {};
    int presetIndex { 0 };
    std::array<char, 64> presetName {};
};

struct AudioToControlEvent
{
    std::uint8_t kind { 0u }; // 1 = param changed from CC, 2 = pending program change
    std::uint16_t index { 0u };
    float value { 0.0f };
};
static_assert(std::is_trivially_copyable_v<AudioToControlEvent>, "AudioToControlEvent must be trivially copyable");

class Abdrsys1mPluginEngine final : public abd::plugin::PluginEngineBase
{
public:
    static constexpr std::size_t kParamCount = ABDRSYS1M::Registry::kParameterCount;

    Abdrsys1mPluginEngine();
    ~Abdrsys1mPluginEngine() override = default;

    void prepare(double sampleRate, int maxBlockSize) noexcept override;
    void reset() noexcept override;

    [[nodiscard]] const char* getEngineTypeId() const noexcept override { return "sys1m_synth"; }
    [[nodiscard]] const char* getEngineDisplayName() const noexcept override { return "ABDRSYS1M"; }
    [[nodiscard]] bool supportsDrumMode() const noexcept override { return false; }
    [[nodiscard]] abd::engines::EngineDescriptor getDescriptor() const noexcept override
    { return { "sys1m_synth", "ABDRSYS1M", false, true, 16 }; }

    [[nodiscard]] int getFactoryPresetCount() const noexcept override;
    [[nodiscard]] const char* getFactoryPresetName(int index) const noexcept override;
    [[nodiscard]] int getFactoryPresetCategory(int index) const noexcept override;
    bool loadFactoryPreset(int index) noexcept override;
    [[nodiscard]] const char* getCurrentPresetName() const noexcept override;

    [[nodiscard]] bool setParamByKey(std::string_view key, float value) noexcept override;
    [[nodiscard]] bool getParamByKey(std::string_view key, float& outValue) const noexcept override;
    [[nodiscard]] std::string serializeStateJson() const override;
    bool deserializeStateJson(std::string_view jsonText) override;

    void noteOn(int midiNote, float velocity01, float accent01 = 0.0f) noexcept override;
    void noteOff(int midiNote) noexcept override;
    void allNotesOff() noexcept override;
    void setSustainPedal(bool down) noexcept override;
    void handleRawMidi(const std::uint8_t* data, std::size_t size) noexcept override;
    void setTransportContext(const abd::engines::EngineTransportContext& ctx) noexcept override;

    bool renderBlock(float* outL, float* outR, int numSamples) noexcept override;
    void processBlockBypassed(float* outL, float* outR, int numSamples) noexcept;

    [[nodiscard]] std::size_t getParamCount() const noexcept override { return kParamCount; }
    [[nodiscard]] const abd::plugin::ParamDescriptor* getParamDescriptors() const noexcept override { return descriptors_.data(); }
    void setParamByIndex(std::uint32_t index, float plainValue) noexcept override;
    [[nodiscard]] float getParamByIndex(std::uint32_t index) const noexcept override;
    [[nodiscard]] std::uint32_t getTailSamples() const noexcept override { return static_cast<std::uint32_t>(sampleRate_ * 0.6); }

    bool mountBankMemory(const void* data, std::size_t sizeBytes) override;
    bool mountBankFromFile(const std::string& filePath);
    [[nodiscard]] std::string getTelemetryJson() const override;
    std::string handleCustomBridgeCall(std::string_view method, std::string_view argsJson) override;

private:
    void drainAudioFeedbackLocked() const noexcept;
    void publishControlSnapshotLocked(const dsp::Sys1mPatch& p, const char* name, int presetIdx) noexcept;

    mutable std::mutex controlMutex_;
    mutable Sys1mSnapshot controlSnap_ {};
    mutable std::array<char, 64> currentPresetName_ {};
    MountedBankData mountedBank_ {};
    std::atomic<bool> bankMounted_ { false };
    std::atomic<float> hostBpm_ { 120.0f };

    std::array<abd::plugin::ParamDescriptor, kParamCount> descriptors_ {};
    mutable abd::synth::FlatParamStore<kParamCount> paramStore_ {};
    abd::plugin::AudioPatchMailbox<Sys1mSnapshot> mailbox_ {};
    abd::plugin::SpscQueue<abd::plugin::SynthUiCommand, 256> uiQueue_ {};
    abd::plugin::SpscQueue<abd::plugin::SynthRawMidiChunk, 64> rawMidiQueue_ {};
    mutable abd::plugin::SpscQueue<AudioToControlEvent, 128> audioToControl_ {};

    Sys1mSnapshot audioSnap_ {};
    std::array<float, kParamCount> appliedAudioParams_ {};
    dsp::Sys1mEngine engine_ {};
    abd::synth::DiagnosticSignalProbe probe_ {};
    abd::plugin::StandaloneSynthTelemetry<128> telemetry_ {};
    double sampleRate_ { 48000.0 };
};

} // namespace abd::sys1m::plugin
