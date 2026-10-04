#include "fm1/FmSynth.h"

#include <algorithm>
#include <cmath>
#include <limits>

namespace fm1 {
namespace {
constexpr double kPi = 3.14159265358979323846;
constexpr double kTwoPi = kPi * 2.0;

// Portions of the algorithm-routing topology below are adapted from Google's
// music-synthesizer-for-android (msfa), Copyright 2012 Google Inc., licensed
// under Apache License 2.0. See third_party/msfa/COPYING and NOTICE.md.
// This file is substantially modified for FM-1 B-Boy Edition.
//
// DX7/msfa algorithm routing flags. These 32 compact topologies mirror the
// routing table used by the msfa lineage found in the stock FM-1 firmware.
// The oscillator/envelope implementation here is intentionally lightweight so
// the desktop simulator can establish the UI/audio architecture before the
// hardware-specific fixed-point core is dropped in.
enum : int {
    OUT_BUS_ONE = 1 << 0,
    OUT_BUS_TWO = 1 << 1,
    OUT_BUS_ADD = 1 << 2,
    IN_BUS_ONE  = 1 << 4,
    IN_BUS_TWO  = 1 << 5,
    FB_IN       = 1 << 6,
    FB_OUT      = 1 << 7
};

constexpr int kAlgorithms[32][6] = {
    {0xc1,0x11,0x11,0x14,0x01,0x14},{0x01,0x11,0x11,0x14,0xc1,0x14},
    {0xc1,0x11,0x14,0x01,0x11,0x14},{0x41,0x11,0x94,0x01,0x11,0x14},
    {0xc1,0x14,0x01,0x14,0x01,0x14},{0x41,0x94,0x01,0x14,0x01,0x14},
    {0xc1,0x11,0x05,0x14,0x01,0x14},{0x01,0x11,0xc5,0x14,0x01,0x14},
    {0x01,0x11,0x05,0x14,0xc1,0x14},{0x01,0x05,0x14,0xc1,0x11,0x14},
    {0xc1,0x05,0x14,0x01,0x11,0x14},{0x01,0x05,0x05,0x14,0xc1,0x14},
    {0xc1,0x05,0x05,0x14,0x01,0x14},{0xc1,0x05,0x11,0x14,0x01,0x14},
    {0x01,0x05,0x11,0x14,0xc1,0x14},{0xc1,0x11,0x02,0x25,0x05,0x14},
    {0x01,0x11,0x02,0x25,0xc5,0x14},{0x01,0x11,0x11,0xc5,0x05,0x14},
    {0xc1,0x14,0x14,0x01,0x11,0x14},{0x01,0x05,0x14,0xc1,0x14,0x14},
    {0x01,0x14,0x14,0xc1,0x14,0x14},{0xc1,0x14,0x14,0x14,0x01,0x14},
    {0xc1,0x14,0x14,0x01,0x14,0x04},{0xc1,0x14,0x14,0x14,0x04,0x04},
    {0xc1,0x14,0x14,0x04,0x04,0x04},{0xc1,0x05,0x14,0x01,0x14,0x04},
    {0x01,0x05,0x14,0xc1,0x14,0x04},{0x04,0xc1,0x11,0x14,0x01,0x14},
    {0xc1,0x14,0x01,0x14,0x04,0x04},{0x04,0xc1,0x11,0x14,0x04,0x04},
    {0xc1,0x14,0x04,0x04,0x04,0x04},{0xc4,0x04,0x04,0x04,0x04,0x04}
};

int clamp99(int v) noexcept { return std::clamp(v, 0, 99); }

double rateSeconds(int rate) noexcept {
    // Musical approximation of the steep DX rate curve: ~9s at 0, ~9ms at 99.
    return std::clamp(9.0 * std::exp(-0.0698 * clamp99(rate)), 0.006, 12.0);
}

} // namespace

FmSynth::FmSynth(std::uint32_t sampleRate) { setSampleRate(sampleRate); setFactoryPatch(0); }

void FmSynth::setSampleRate(std::uint32_t sampleRate) noexcept {
    sampleRate_ = std::max<std::uint32_t>(8000, sampleRate);
}

void FmSynth::Envelope::start(const OperatorParams& params) noexcept {
    rates = params.rates;
    levels = params.levels;
    stage = 0;
    value = 0.0;
    target = static_cast<double>(std::clamp(levels[0], 0, 99)) / 99.0;
    released = false;
    finished = false;
}

void FmSynth::Envelope::release() noexcept {
    if (finished) return;
    released = true;
    stage = 3;
    target = static_cast<double>(std::clamp(levels[3], 0, 99)) / 99.0;
}

double FmSynth::Envelope::advance(double sampleRate) noexcept {
    if (finished) return value;
    const int s = std::clamp(stage, 0, 3);
    const double seconds = rateSeconds(rates[static_cast<std::size_t>(s)]);
    const double coeff = 1.0 - std::exp(-1.0 / std::max(1.0, seconds * sampleRate));
    value += (target - value) * coeff;

    if (std::abs(target - value) < 0.0007) {
        value = target;
        if (!released && stage < 2) {
            ++stage;
            target = static_cast<double>(std::clamp(levels[static_cast<std::size_t>(stage)], 0, 99)) / 99.0;
        } else if (released && stage == 3 && value <= 0.0015) {
            value = 0.0;
            finished = true;
        }
    }
    return value;
}

double FmSynth::ratioFor(const OperatorParams& op) noexcept {
    if (op.coarse == 0) return 0.5 + static_cast<double>(op.fine) / 200.0;
    const double base = static_cast<double>(std::clamp(op.coarse, 1, 31));
    return base * (1.0 + static_cast<double>(std::clamp(op.fine, 0, 99)) / 100.0);
}

double FmSynth::levelFor(int level) noexcept {
    const double n = static_cast<double>(clamp99(level)) / 99.0;
    // Preserve useful low-level modulation while giving the upper range punch.
    return n * n;
}

FmSynth::Voice& FmSynth::allocateVoice() noexcept {
    for (auto& v : voices_) if (!v.active) return v;
    for (auto& v : voices_) if (!v.keyDown) return v;
    return *std::min_element(voices_.begin(), voices_.end(), [](const Voice& a, const Voice& b) {
        return a.age < b.age;
    });
}

void FmSynth::noteOn(int midiNote, float velocity) noexcept {
    midiNote = std::clamp(midiNote + patch_.transpose, 0, 127);
    velocity = std::clamp(velocity, 0.01f, 1.0f);
    if (monophonic_) panic();

    auto& v = allocateVoice();
    v = Voice{};
    v.active = true;
    v.keyDown = true;
    v.midiNote = midiNote;
    v.velocity = velocity;
    v.age = ageCounter_++;
    for (std::size_t op = 0; op < kOperatorCount; ++op) v.env[op].start(patch_.op[op]);
}

void FmSynth::noteOff(int midiNote) noexcept {
    const int target = std::clamp(midiNote + patch_.transpose, 0, 127);
    for (auto& v : voices_) {
        if (!v.active || !v.keyDown || v.midiNote != target) continue;
        v.keyDown = false;
        for (auto& e : v.env) e.release();
    }
}

void FmSynth::allNotesOff() noexcept {
    for (auto& v : voices_) {
        if (!v.active) continue;
        v.keyDown = false;
        for (auto& e : v.env) e.release();
    }
}

void FmSynth::panic() noexcept {
    for (auto& v : voices_) v = Voice{};
    lfoPhase_ = 0.0;
}

bool FmSynth::hasActiveVoices() const noexcept {
    for (const auto& v : voices_) if (v.active) return true;
    return false;
}

double FmSynth::renderVoice(Voice& v, double lfo) noexcept {
    if (!v.active) return 0.0;
    const double baseHz = 440.0 * std::pow(2.0, (static_cast<double>(v.midiNote) - 69.0) / 12.0);
    double bus[3] = {0.0, 0.0, 0.0};
    bool has[3] = {true, false, false};
    double output = 0.0;
    double maxEnv = 0.0;

    const int algorithm = std::clamp(patch_.algorithm, 0, 31);
    for (std::size_t opIndex = 0; opIndex < kOperatorCount; ++opIndex) {
        const auto& op = patch_.op[opIndex];
        const int flags = kAlgorithms[algorithm][opIndex];
        const int inBus = (flags >> 4) & 3;
        const int outBus = flags & 3;
        const bool add = (flags & OUT_BUS_ADD) != 0;

        const double env = v.env[opIndex].advance(static_cast<double>(sampleRate_));
        maxEnv = std::max(maxEnv, env);
        const double amplitude = levelFor(op.outputLevel) * env * static_cast<double>(v.velocity);
        const double detuneCents = static_cast<double>(std::clamp(op.detune, -7, 7)) * 3.0;
        const double hz = baseHz * ratioFor(op) * std::pow(2.0, detuneCents / 1200.0);
        const double phaseInc = kTwoPi * hz / static_cast<double>(sampleRate_);

        double modulation = inBus == 0 ? 0.0 : bus[inBus];
        if ((flags & (FB_IN | FB_OUT)) == (FB_IN | FB_OUT) && patch_.feedback > 0) {
            const double fb = (v.feedbackSample + v.feedbackPrev) * 0.5;
            modulation += fb * (0.45 + 0.48 * static_cast<double>(patch_.feedback));
        }

        const double lfoPitch = lfo * (static_cast<double>(patch_.lfoDepth) / 99.0) * 0.018;
        const double signal = std::sin(v.phase[opIndex] + modulation * 6.0 + lfoPitch) * amplitude;
        v.phase[opIndex] += phaseInc;
        if (v.phase[opIndex] >= kTwoPi) v.phase[opIndex] = std::fmod(v.phase[opIndex], kTwoPi);

        if ((flags & FB_OUT) != 0) {
            v.feedbackPrev = v.feedbackSample;
            v.feedbackSample = signal;
        }

        if (outBus == 0) {
            output += signal;
        } else {
            if (add && has[outBus]) bus[outBus] += signal;
            else bus[outBus] = signal;
            has[outBus] = true;
        }
    }

    if (!v.keyDown && maxEnv < 0.0015) v.active = false;
    return std::tanh(output * 0.72);
}

void FmSynth::renderAdd(float* output, unsigned int frames) noexcept {
    if (output == nullptr || frames == 0) return;
    const double lfoHz = 0.08 + 10.0 * static_cast<double>(clamp99(patch_.lfoRate)) / 99.0;
    const double lfoInc = kTwoPi * lfoHz / static_cast<double>(sampleRate_);

    for (unsigned int i = 0; i < frames; ++i) {
        const double lfo = std::sin(lfoPhase_);
        lfoPhase_ += lfoInc;
        if (lfoPhase_ >= kTwoPi) lfoPhase_ -= kTwoPi;

        double sample = 0.0;
        for (auto& v : voices_) sample += renderVoice(v, lfo);
        output[i] += static_cast<float>(sample * static_cast<double>(gain_) * 0.24);
    }
}

void FmSynth::setGain(float gain) noexcept { gain_ = std::clamp(gain, 0.0f, 1.5f); }
void FmSynth::setAlgorithm(int algorithm) noexcept { patch_.algorithm = std::clamp(algorithm, 0, 31); }
void FmSynth::setFeedback(int feedback) noexcept { patch_.feedback = std::clamp(feedback, 0, 7); }
void FmSynth::setOperatorLevel(std::size_t op, int value) noexcept { if (op < kOperatorCount) patch_.op[op].outputLevel = clamp99(value); }
void FmSynth::setOperatorCoarse(std::size_t op, int value) noexcept { if (op < kOperatorCount) patch_.op[op].coarse = std::clamp(value, 0, 31); }
void FmSynth::setOperatorFine(std::size_t op, int value) noexcept { if (op < kOperatorCount) patch_.op[op].fine = clamp99(value); }
void FmSynth::setOperatorDetune(std::size_t op, int value) noexcept { if (op < kOperatorCount) patch_.op[op].detune = std::clamp(value, -7, 7); }
void FmSynth::setOperatorRate(std::size_t op, std::size_t stage, int value) noexcept { if (op < kOperatorCount && stage < 4) patch_.op[op].rates[stage] = clamp99(value); }
void FmSynth::setOperatorEnvLevel(std::size_t op, std::size_t stage, int value) noexcept { if (op < kOperatorCount && stage < 4) patch_.op[op].levels[stage] = clamp99(value); }

void FmSynth::setFactoryPatch(std::size_t index) noexcept {
    factoryPatchIndex_ = index % kFactoryPatchCount;
    patch_ = factoryPatch(factoryPatchIndex_);
    panic();
}

FmSynth::Patch FmSynth::factoryPatch(std::size_t index) noexcept {
    Patch p;
    for (std::size_t i = 0; i < kOperatorCount; ++i) {
        p.op[i].coarse = static_cast<int>(i % 3) + 1;
        p.op[i].fine = 0;
        p.op[i].detune = 0;
        p.op[i].outputLevel = i < 2 ? 90 : 72;
    }

    switch (index % kFactoryPatchCount) {
        case 0: // familiar electric-piano territory
            p.name = "E.PIANO 1"; p.algorithm = 4; p.feedback = 3; p.lfoRate = 22; p.lfoDepth = 4;
            p.op[0].coarse=1; p.op[0].outputLevel=96; p.op[0].rates={95,50,35,35}; p.op[0].levels={99,76,63,0};
            p.op[1].coarse=1; p.op[1].outputLevel=76; p.op[1].rates={94,34,28,30}; p.op[1].levels={99,60,48,0};
            p.op[2].coarse=3; p.op[2].outputLevel=72; p.op[2].rates={96,38,28,32}; p.op[2].levels={99,52,34,0};
            p.op[3].coarse=1; p.op[3].outputLevel=88; p.op[3].rates={94,52,35,36}; p.op[3].levels={99,72,58,0};
            p.op[4].coarse=2; p.op[4].outputLevel=62; p.op[5].coarse=1; p.op[5].outputLevel=82;
            break;
        case 1:
            p.name="NEON BELL"; p.algorithm=7; p.feedback=5; p.lfoRate=35; p.lfoDepth=3;
            for(auto& o:p.op){o.rates={99,72,58,56};o.levels={99,45,18,0};}
            p.op[0].coarse=1;p.op[1].coarse=2;p.op[2].coarse=3;p.op[3].coarse=5;p.op[4].coarse=7;p.op[5].coarse=1;
            break;
        case 2:
            p.name="STREET BASS"; p.algorithm=15; p.feedback=6; p.transpose=-12; p.lfoRate=12; p.lfoDepth=0;
            for(auto& o:p.op){o.rates={99,76,55,38};o.levels={99,82,74,0};o.outputLevel=76;}
            p.op[0].outputLevel=99;p.op[0].coarse=1;p.op[1].coarse=1;p.op[2].coarse=2;p.op[4].coarse=1;
            break;
        case 3:
            p.name="GLASS PAD"; p.algorithm=21; p.feedback=2; p.lfoRate=18; p.lfoDepth=20;
            for(auto& o:p.op){o.rates={36,28,24,25};o.levels={88,82,76,0};o.outputLevel=68;}
            p.op[0].outputLevel=90;p.op[3].outputLevel=82;p.op[5].outputLevel=78;
            break;
        case 4:
            p.name="FUTURE BRASS"; p.algorithm=18; p.feedback=4; p.lfoRate=28; p.lfoDepth=9;
            for(auto& o:p.op){o.rates={78,48,38,38};o.levels={99,78,70,0};}
            p.op[0].outputLevel=95;p.op[3].outputLevel=88;p.op[5].outputLevel=86;
            break;
        case 5:
            p.name="DIGI PLUCK"; p.algorithm=29; p.feedback=1; p.lfoRate=40; p.lfoDepth=2;
            for(auto& o:p.op){o.rates={99,88,78,72};o.levels={99,28,8,0};o.outputLevel=72;}
            p.op[0].outputLevel=96;p.op[2].coarse=2;p.op[4].coarse=4;
            break;
        case 6:
            p.name="SUBWAY ORGAN"; p.algorithm=31; p.feedback=0; p.lfoRate=32; p.lfoDepth=11;
            for(std::size_t i=0;i<kOperatorCount;++i){auto& o=p.op[i];o.rates={99,99,99,42};o.levels={90,90,90,0};o.coarse=static_cast<int>(i%3)+1;o.outputLevel=55 + static_cast<int>(i)*5;}
            break;
        default:
            p.name="CYBER KEYS"; p.algorithm=11; p.feedback=4; p.lfoRate=52; p.lfoDepth=7;
            for(auto& o:p.op){o.rates={94,54,44,42};o.levels={99,66,54,0};o.outputLevel=72;}
            p.op[0].outputLevel=94;p.op[1].coarse=2;p.op[2].coarse=4;p.op[3].coarse=1;p.op[4].coarse=3;
            break;
    }
    return p;
}

const char* FmSynth::noteName(int midiNote) noexcept {
    static constexpr const char* names[12] = {"C","C#","D","D#","E","F","F#","G","G#","A","A#","B"};
    midiNote = std::clamp(midiNote, 0, 127);
    return names[midiNote % 12];
}

} // namespace fm1
