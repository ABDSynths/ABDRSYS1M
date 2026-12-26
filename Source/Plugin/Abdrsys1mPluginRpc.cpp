#include "Abdrsys1mPluginAdapter.h"
#include "Dsp/Sys1mPrmLoader.h"
#include "Generated/EmbeddedFactoryBank.gen.h"
#include "PluginWrapper/StandaloneSynthRpc.h"
#include "Sys1mBankCodec.h"
#include "Sys1mParamBridge.h"

#if defined(ABDRSYS1M_HAS_WORKSPACE_SEEDER)
#include "PluginWrapper/BanksWorkspaceSeeder.h"
#include "PluginWrapper/BanksWorkspaceService.h"
#endif

#include <algorithm>
#include <cctype>
#include <filesystem>
#include <fstream>
#include <sstream>
#include <string>
#include <vector>

namespace abd::sys1m::plugin
{
namespace
{
bool hasValidBankExt(const std::filesystem::path& p)
{
    std::string ext = p.extension().string();
    for (char& c : ext) c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
    return ext == ".abdbank" || ext == ".prm";
}

bool isInsideWorkspaceRoot(const std::filesystem::path& candidate, const std::filesystem::path& rootDir)
{
    if (rootDir.empty()) return false;
    std::error_code ec;
    const auto canonRoot = std::filesystem::weakly_canonical(rootDir, ec);
    if (ec || canonRoot.empty()) return false;
    const auto rel = candidate.lexically_relative(canonRoot);
    if (rel.empty() || rel.is_absolute()) return false;
    const auto first = *rel.begin();
    return first != ".." && !first.empty();
}

bool isAllowedBankPath(std::string_view rawPath, std::filesystem::path& outCanon)
{
    if (rawPath.empty() || rawPath.size() > 1024u || rawPath.find('\0') != std::string_view::npos) return false;
    if (rawPath.find("..") != std::string_view::npos) return false;
    const std::filesystem::path raw(rawPath);
    if (!hasValidBankExt(raw)) return false;
    std::error_code ec;
    outCanon = std::filesystem::weakly_canonical(raw, ec);
    if (ec || outCanon.empty() || !std::filesystem::is_regular_file(outCanon, ec)) return false;
#if defined(ABDRSYS1M_HAS_WORKSPACE_SEEDER)
    if (abd::plugin::isSuiteWorkspaceConfigured())
    {
        abd::plugin::BanksWorkspaceService svc;
        if (isInsideWorkspaceRoot(outCanon, svc.getBanksRootDir())) return true;
    }
    const auto modDir = abd::plugin::getCurrentModuleDirectory();
    if (!modDir.empty() && isInsideWorkspaceRoot(outCanon, modDir / "FactoryBanks")) return true;
#endif
    return false;
}
} // namespace

bool Abdrsys1mPluginEngine::mountBankMemory(const void* data, std::size_t sizeBytes)
{
    if (!data || sizeBytes == 0u || sizeBytes > 16u * 1024u * 1024u) return false;
    MountedBankData parsed {};
    if (!parseSys1mBankBytes(data, sizeBytes, parsed)) return false;
    std::lock_guard<std::mutex> lk(controlMutex_);
    mountedBank_ = parsed;
    bankMounted_.store(true, std::memory_order_release);
    publishControlSnapshotLocked(mountedBank_.presets[0].patch, mountedBank_.presets[0].name.data(), 0);
    return true;
}

bool Abdrsys1mPluginEngine::mountBankFromFile(const std::string& filePath)
{
    std::filesystem::path canon;
    if (!isAllowedBankPath(filePath, canon)) return false;
    std::ifstream in(canon, std::ios::binary | std::ios::ate);
    if (!in.is_open()) return false;
    const auto sz = in.tellg();
    if (sz <= 0 || sz > 16 * 1024 * 1024) return false;
    std::vector<std::uint8_t> buf(static_cast<std::size_t>(sz));
    in.seekg(0, std::ios::beg);
    if (!in.read(reinterpret_cast<char*>(buf.data()), sz)) return false;
    return mountBankMemory(buf.data(), buf.size());
}

std::string Abdrsys1mPluginEngine::getTelemetryJson() const
{
    return telemetry_.buildTelemetryJson(bankMounted_.load(std::memory_order_relaxed), 0u, getCurrentPresetName());
}

std::string Abdrsys1mPluginEngine::handleCustomBridgeCall(std::string_view method, std::string_view argsJson)
{
    abd::plugin::CanonicalSynthRpcHooks hooks {};
    hooks.isBankMounted = [this]() { return bankMounted_.load(std::memory_order_relaxed); };
    hooks.mountedWaveCount = []() { return 0u; };
    hooks.setPitchBend = [this](float v) {
        const int raw = std::clamp(static_cast<int>(std::lround(8192.0f + std::clamp(v, -1.0f, 1.0f) * 8191.0f)), 0, 16383);
        const std::uint8_t msg[3] = { 0xE0u, static_cast<std::uint8_t>(raw & 0x7F), static_cast<std::uint8_t>((raw >> 7) & 0x7F) };
        handleRawMidi(msg, 3);
    };
    hooks.setModWheel = [this](float v) {
        const std::uint8_t msg[3] = { 0xB0u, 1u, static_cast<std::uint8_t>(std::clamp(static_cast<int>(std::lround(v * 127.0f)), 0, 127)) };
        handleRawMidi(msg, 3);
    };
    hooks.mountBankFromFile = [this](const std::string& fp) { return mountBankFromFile(fp); };
    hooks.mountBankFromMemory = [this](const void* d, std::size_t sz) { return mountBankMemory(d, sz); };
    hooks.bootstrapWorkspace = [this]() {
#if defined(ABDRSYS1M_HAS_WORKSPACE_SEEDER)
        std::vector<abd::plugin::FactoryBankSeed> seeds;
        abd::plugin::FactoryBankSeed s;
        s.filename = "Roland_System1m.abdbank";
        s.embeddedData = ABDRSYS1M::Registry::kRolandSystem1mAbdbank.data();
        s.embeddedSize = ABDRSYS1M::Registry::kRolandSystem1mAbdbank.size();
        seeds.push_back(std::move(s));
        const auto res = abd::plugin::ensureModelWorkspace("ABDRSYS1M", seeds);
        if (!res.configured) return false;
        const auto bankPath = abd::plugin::findFactoryBankInWorkspace("ABDRSYS1M", "Roland_System1m.abdbank");
        const bool mounted = !bankPath.empty() && mountBankFromFile(bankPath.string());
        bankMounted_.store(mounted, std::memory_order_release);
        return mounted;
#else
        return mountBankMemory(ABDRSYS1M::Registry::kRolandSystem1mAbdbank.data(),
                               ABDRSYS1M::Registry::kRolandSystem1mAbdbank.size());
#endif
    };
    hooks.customMethod = [this](std::string_view m, const choc::value::Value& args, bool parsed, std::string_view) -> std::string {
        if (m == "importPrmText" && parsed && args.isObject())
        {
            const std::string text = args["text"].getWithDefault<std::string>("");
            if (text.empty() || text.size() > 65536u) return "{\"ok\":false,\"error\":\"invalid_prm\"}";
            dsp::Sys1mPatch p = dsp::Sys1mPatch::initSaw();
            char name[32] {};
            if (!dsp::parseSys1mPrm(text, p, name)) return "{\"ok\":false,\"error\":\"parse_failed\"}";
            {
                std::lock_guard<std::mutex> lk(controlMutex_);
                publishControlSnapshotLocked(p, name[0] ? name : "Imported PRM", controlSnap_.presetIndex);
            }
            return serializeStateJson();
        }
        if (m == "exportPrmText")
        {
            std::string prm;
            {
                std::lock_guard<std::mutex> lk(controlMutex_);
                drainAudioFeedbackLocked();
                prm = dsp::serializeSys1mPrm(controlSnap_.patch, currentPresetName_.data());
            }
            std::ostringstream os;
            os.imbue(std::locale::classic());
            os << "{\"ok\":true,\"text\":\"" << abd::plugin::jsonEscape(prm) << "\"}";
            return os.str();
        }
        return {};
    };
    return abd::plugin::handleCanonicalSynthRpc(*this, probe_, hooks, method, argsJson);
}

} // namespace abd::sys1m::plugin
