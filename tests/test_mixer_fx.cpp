#include "fm1/MixerFx.h"

#include <array>
#include <cassert>
#include <cmath>
#include <iostream>
#include <vector>

namespace {
constexpr std::size_t kFrames = 512;

std::array<std::vector<float>, fm1::MixerFx::kChannelCount> buffers(float value = 0.0f) {
    std::array<std::vector<float>, fm1::MixerFx::kChannelCount> result;
    for (auto& b : result) b.assign(kFrames, value);
    return result;
}

std::array<float*, fm1::MixerFx::kChannelCount> pointers(
    std::array<std::vector<float>, fm1::MixerFx::kChannelCount>& b) {
    std::array<float*, fm1::MixerFx::kChannelCount> p{};
    for (std::size_t i = 0; i < p.size(); ++i) p[i] = b[i].data();
    return p;
}
}

int main() {
    {
        fm1::MixerFx fx(1000);
        assert(std::abs(fx.duckAttackMs() - 10.0f) < 0.001f);
        assert(std::abs(fx.duckReleaseMs() - 120.0f) < 0.001f);
        auto in = buffers();
        in[0][0] = 0.25f;
        in[1][0] = 0.50f;
        std::vector<float> out(kFrames, 0.0f);
        auto p = pointers(in);
        fx.process(p, out.data(), out.size(), 120.0f);
        assert(std::abs(out[0] - 0.75f) < 0.0001f);
    }


    {
        fm1::MixerFx fx(1000);
        fx.channel(1).muted = true;
        auto in = buffers();
        in[0].assign(kFrames, 0.25f);
        in[1].assign(kFrames, 0.50f);
        std::vector<float> out(kFrames, 0.0f);
        auto p = pointers(in);
        fx.process(p, out.data(), out.size(), 120.0f);
        assert(out[0] > 0.25f); // short de-click fade begins from the current live level
        assert(std::abs(out.back() - 0.25f) < 0.001f);
    }

    {
        // Muting a source stops new dry/send signal but does not kill a delay
        // repeat that was already circulating in the shared bus.
        fm1::MixerFx fx(1000);
        fx.channel(0).delaySend = 1.0f;
        fx.setDelayMode(fm1::DelayMode::Slap);
        fx.setDelayFeedback(0.0f);
        fx.setDelayReturn(1.0f);

        auto in = buffers();
        in[0][0] = 1.0f;
        auto p = pointers(in);
        std::vector<float> first(64, 0.0f);
        fx.process(p, first.data(), first.size(), 120.0f);

        fx.channel(0).muted = true;
        auto silent = buffers();
        auto sp = pointers(silent);
        std::vector<float> second(128, 0.0f);
        fx.process(sp, second.data(), second.size(), 120.0f);
        assert(second[56] > 0.90f); // 120-sample slap: 64 + 56
    }

    {
        fm1::MixerFx fx(1000);
        fx.channel(0).duck = 1.0f;
        fx.setDuckAttackMs(0.0f);
        fx.setDuckReleaseMs(100.0f);
        fx.triggerDuck();
        auto in = buffers();
        in[0].assign(kFrames, 1.0f);
        std::vector<float> out(kFrames, 0.0f);
        auto p = pointers(in);
        fx.process(p, out.data(), out.size(), 120.0f);
        assert(out[0] < 0.20f);
        assert(out[400] > out[0]);
    }

    {
        fm1::MixerFx fx(1000);
        fx.channel(0).duck = 1.0f;
        fx.setDuckAttackMs(10.0f);
        fx.setDuckReleaseMs(120.0f);
        fx.triggerDuck();
        auto in = buffers();
        in[0].assign(kFrames, 1.0f);
        std::vector<float> out(kFrames, 0.0f);
        auto p = pointers(in);
        fx.process(p, out.data(), out.size(), 120.0f);
        assert(out[0] > out[8]);      // attack ramps into deeper ducking
        assert(out[9] < 0.20f);       // 10 ms reaches full duck at 1 kHz
        assert(out[80] > out[9]);     // release returns toward unity afterwards
    }

    {
        fm1::MixerFx fx(1000);
        fx.setDuckAttackMs(0.0f);
        fx.setDuckSourcePad(7);
        assert(fx.duckSourcePad() == 7);
        assert(!fx.triggerDuckFromPad(0));
        assert(fx.duckEnvelope() == 0.0f);
        assert(fx.triggerDuckFromPad(7));
        assert(fx.duckEnvelope() == 1.0f);
        fx.setDuckSourcePad(999);
        assert(fx.duckSourcePad() == fm1::MixerFx::kDuckSourcePadCount - 1);
    }

    {
        fm1::MixerFx fx(1000);
        fx.channel(0).delaySend = 1.0f;
        fx.setDelayMode(fm1::DelayMode::Slap); // 120 ms at any tempo
        fx.setDelayFeedback(0.0f);
        fx.setDelayReturn(1.0f);
        auto in = buffers();
        in[0][0] = 1.0f;
        std::vector<float> out(kFrames, 0.0f);
        auto p = pointers(in);
        fx.process(p, out.data(), out.size(), 120.0f);
        assert(out[0] > 0.99f);       // dry
        assert(out[120] > 0.90f);     // wet slap
    }

    {
        fm1::MixerFx fx(1000);
        fx.channel(0).lofiSend = 1.0f;
        fx.setLofiCharacter(1.0f);
        fx.setLofiReturn(1.0f);
        auto in = buffers();
        for (std::size_t i = 0; i < kFrames; ++i) in[0][i] = static_cast<float>(i) / static_cast<float>(kFrames);
        std::vector<float> out(kFrames, 0.0f);
        auto p = pointers(in);
        fx.process(p, out.data(), out.size(), 120.0f);
        // Lo-fi send is parallel: the held/quantized wet path makes neighbouring samples diverge from dry-only output.
        assert(std::abs(out[105] - in[0][105]) > 0.001f);
    }

    {
        fm1::MixerFx fx(44100);
        fx.channel(0).compressor = 1.0f;
        auto in = buffers();
        in[0].assign(kFrames, 1.0f);
        std::vector<float> out(kFrames, 0.0f);
        auto p = pointers(in);
        fx.process(p, out.data(), out.size(), 120.0f);
        assert(std::isfinite(out.back()));
        assert(out.back() < 1.25f);
    }

    std::cout << "MixerFx tests passed\n";
    return 0;
}
