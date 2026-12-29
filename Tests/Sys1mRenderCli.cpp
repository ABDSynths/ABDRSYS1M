// Sys1mRenderCli.cpp — Headless 96 kHz 32f stereo WAV renderer for ABDRSYS1M DSP verification.
#include "Dsp/Sys1mEngine.h"
#include "Dsp/Sys1mPrmLoader.h"

#include <DspCore/MinimalWavCodec.h>

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <memory>
#include <string>
#include <vector>

using namespace abd::sys1m::dsp;

namespace
{
struct TimedEv
{
    double tSec{0.0};
    int type{0}; // 0=noteOn, 1=noteOff, 2=cc
    int a{0};
    int b{0};
};

std::vector<TimedEv> parseMinimalMidiEvents(const std::string& jsonStr)
{
    std::vector<TimedEv> out;
    std::size_t pos = 0;
    while ((pos = jsonStr.find('{', pos)) != std::string::npos)
    {
        const std::size_t end = jsonStr.find('}', pos);
        if (end == std::string::npos) break;
        const std::string obj = jsonStr.substr(pos, end - pos + 1);
        pos = end + 1;

        auto findNum = [&](const char* key, double def) -> double {
            const std::string k = std::string("\"") + key + "\"";
            auto p = obj.find(k);
            if (p == std::string::npos) return def;
            p = obj.find(':', p);
            if (p == std::string::npos) return def;
            return std::atof(obj.c_str() + p + 1);
        };
        TimedEv ev;
        ev.tSec = findNum("tSec", 0.0);
        if (obj.find("\"noteOn\"") != std::string::npos)
        {
            ev.type = 0;
            ev.a = static_cast<int>(findNum("note", 60));
            ev.b = static_cast<int>(findNum("velocity", 100));
            out.push_back(ev);
        }
        else if (obj.find("\"noteOff\"") != std::string::npos)
        {
            ev.type = 1;
            ev.a = static_cast<int>(findNum("note", 60));
            out.push_back(ev);
        }
        else if (obj.find("\"cc\"") != std::string::npos)
        {
            ev.type = 2;
            ev.a = static_cast<int>(findNum("cc", 0));
            ev.b = static_cast<int>(findNum("value", 0));
            out.push_back(ev);
        }
    }
    std::sort(out.begin(), out.end(), [](const TimedEv& x, const TimedEv& y) { return x.tSec < y.tSec; });
    return out;
}
} // namespace

int main(int argc, char** argv)
{
    double sr = 96000.0;
    double durSec = 1.0;
    int midiNote = 36;
    int velocity = 100;
    double noteOffSec = 0.85;
    int transposeSt = 0;
    std::string outPath;
    std::string prmPath;
    std::string eventsJson;
    std::vector<std::pair<int, int>> ccs;

    for (int i = 1; i < argc; ++i)
    {
        const std::string arg = argv[i];
        auto nextStr = [&]() -> std::string { return (i + 1 < argc) ? std::string(argv[++i]) : std::string(); };
        if (arg == "--sr") sr = std::atof(nextStr().c_str());
        else if (arg == "--dur-sec") durSec = std::atof(nextStr().c_str());
        else if (arg == "--midi-note") midiNote = std::atoi(nextStr().c_str());
        else if (arg == "--velocity") velocity = std::atoi(nextStr().c_str());
        else if (arg == "--note-off-sec") noteOffSec = std::atof(nextStr().c_str());
        else if (arg == "--hw-transpose-24") transposeSt = 24;
        else if (arg == "--transpose-st") transposeSt = std::atoi(nextStr().c_str());
        else if (arg == "--prm") prmPath = nextStr();
        else if (arg == "--out") outPath = nextStr();
        else if (arg == "--midi-events-json") eventsJson = nextStr();
        else if (arg == "--midi-cc")
        {
            const std::string kv = nextStr();
            const auto eq = kv.find('=');
            if (eq != std::string::npos)
                ccs.emplace_back(std::atoi(kv.substr(0, eq).c_str()), std::atoi(kv.substr(eq + 1).c_str()));
        }
    }

    if (outPath.empty())
    {
        std::fprintf(stderr, "Usage: Sys1mRenderCli --out <wav> [--sr 96000] [--dur-sec 1.0] [--midi-note 36] [--midi-cc cc=val] [--hw-transpose-24]\n");
        return 2;
    }

    auto eng = std::make_unique<Sys1mEngine>();
    constexpr int kBlock = 128;
    eng->prepare(sr, kBlock);
    auto patch = Sys1mPatch::initSaw();
    if (!prmPath.empty())
    {
        std::ifstream pfs(prmPath, std::ios::binary);
        if (!pfs.is_open())
        {
            std::fprintf(stderr, "Failed to open PRM file: %s\n", prmPath.c_str());
            return 4;
        }
        const std::string prmText((std::istreambuf_iterator<char>(pfs)), std::istreambuf_iterator<char>());
        (void)parseSys1mPrm(prmText, patch);
    }
    patch.transposeSemitones += transposeSt;
    for (const auto& [cc, val] : ccs)
        applyWireCcToPatch(patch, static_cast<uint8_t>(cc), static_cast<uint8_t>(val));
    eng->setPatch(patch);

    auto events = parseMinimalMidiEvents(eventsJson);
    if (events.empty() && midiNote >= 0)
    {
        events.push_back({0.0, 0, midiNote, velocity});
        if (noteOffSec > 0.0 && noteOffSec < durSec)
            events.push_back({noteOffSec, 1, midiNote, 0});
    }

    const std::size_t totalFrames = static_cast<std::size_t>(std::max<long long>(64LL, std::llround(sr * durSec)));
    std::vector<float> outL(totalFrames, 0.0f);
    std::vector<float> outR(totalFrames, 0.0f);
    std::size_t nextEv = 0;

    for (std::size_t pos = 0; pos < totalFrames; pos += kBlock)
    {
        const double tNow = static_cast<double>(pos) / sr;
        while (nextEv < events.size() && tNow >= events[nextEv].tSec)
        {
            const auto& ev = events[nextEv++];
            if (ev.type == 0) eng->noteOn(ev.a, static_cast<float>(ev.b) / 127.0f);
            else if (ev.type == 1) eng->noteOff(ev.a);
            else if (ev.type == 2)
            {
                applyWireCcToPatch(patch, static_cast<uint8_t>(ev.a), static_cast<uint8_t>(ev.b));
                eng->setPatch(patch);
            }
        }
        const int n = static_cast<int>(std::min<std::size_t>(kBlock, totalFrames - pos));
        eng->renderBlock(outL.data() + pos, outR.data() + pos, n);
    }

    std::vector<float> interleaved(totalFrames * 2u, 0.0f);
    for (std::size_t i = 0; i < totalFrames; ++i)
    {
        interleaved[i * 2u] = outL[i];
        interleaved[i * 2u + 1u] = outR[i];
    }
    const auto wavBytes = abd::dsp::encodeWavFloat32(interleaved, 2u, static_cast<std::uint32_t>(sr));
    std::ofstream ofs(outPath, std::ios::binary | std::ios::trunc);
    if (!ofs.is_open())
    {
        std::fprintf(stderr, "Failed to open output WAV: %s\n", outPath.c_str());
        return 3;
    }
    ofs.write(reinterpret_cast<const char*>(wavBytes.data()), static_cast<std::streamsize>(wavBytes.size()));
    return 0;
}
