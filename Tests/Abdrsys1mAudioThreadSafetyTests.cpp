#include "Plugin/Abdrsys1mPluginAdapter.h"

#include <array>
#include <atomic>
#include <cmath>
#include <thread>

int main()
{
    auto eng = abd::plugin::createPluginEngine();
    eng->prepare(48000.0, 128);
    std::atomic<bool> stop { false };
    std::atomic<int> bad { 0 };

    std::thread ctrl([&]() {
        for (int i = 0; i < 160; ++i)
        {
            (void)eng->setParamByKey("lpf_cutoff", 200.0f + static_cast<float>(i) * 40.0f);
            (void)eng->setParamByKey("jack_filter_lfo_in", static_cast<float>(i % 9));
            if ((i % 20) == 0) (void)eng->loadFactoryPreset(i % 24);
            (void)eng->getTelemetryJson();
        }
        stop.store(true);
    });

    std::array<float, 128> l {}, r {};
    while (!stop.load())
    {
        eng->noteOn(60, 0.8f);
        (void)eng->renderBlock(l.data(), r.data(), 128);
        for (int i = 0; i < 128; ++i)
            if (!std::isfinite(l[i]) || !std::isfinite(r[i])) bad.fetch_add(1);
    }
    ctrl.join();
    return bad.load() == 0 ? 0 : 1;
}
