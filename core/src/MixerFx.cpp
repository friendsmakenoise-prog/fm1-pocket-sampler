#include "fm1/MixerFx.h"

#include <algorithm>
#include <cmath>

namespace fm1 {
namespace {
constexpr float kPi = 3.14159265358979323846f;
constexpr float kMinBpm = 30.0f;
constexpr float kMaxDelaySeconds = 0.75f;

float clamp01(float value) noexcept {
    return std::clamp(value, 0.0f, 1.0f);
}

float dbToLinear(float db) noexcept {
    return std::pow(10.0f, db / 20.0f);
}
}

MixerFx::MixerFx(std::uint32_t sampleRate) {
    setSampleRate(sampleRate);
}

void MixerFx::setSampleRate(std::uint32_t sampleRate) {
    sampleRate_ = std::max<std::uint32_t>(1000, sampleRate);
    rebuildDelayBuffer();
    reset();
}

ChannelFxSettings& MixerFx::channel(std::size_t index) noexcept {
    return channels_[std::min<std::size_t>(index, kChannelCount - 1)];
}

const ChannelFxSettings& MixerFx::channel(std::size_t index) const noexcept {
    return channels_[std::min<std::size_t>(index, kChannelCount - 1)];
}

void MixerFx::setMasterCompressor(float amount) noexcept {
    masterCompressor_ = clamp01(amount);
}

const char* MixerFx::delayModeLabel() const noexcept {
    switch (delayMode_) {
        case DelayMode::Room: return "ROOM";
        case DelayMode::Slap: return "SLAP";
        case DelayMode::Eighth: return "1/8";
        case DelayMode::EighthDotted: return "1/8D";
        case DelayMode::Sixteenth: return "1/16";
        case DelayMode::SixteenthTriplet: return "1/16T";
        case DelayMode::Count: break;
    }
    return "1/8";
}

void MixerFx::setDelayFeedback(float amount) noexcept {
    delayFeedback_ = std::clamp(amount, 0.0f, 0.88f);
}

void MixerFx::setDelayReturn(float amount) noexcept {
    delayReturn_ = clamp01(amount);
}

void MixerFx::setLofiCharacter(float amount) noexcept {
    lofiCharacter_ = clamp01(amount);
}

void MixerFx::setLofiReturn(float amount) noexcept {
    lofiReturn_ = clamp01(amount);
}

void MixerFx::setDuckAttackMs(float milliseconds) noexcept {
    duckAttackMs_ = std::clamp(milliseconds, 0.0f, 250.0f);
}

void MixerFx::setDuckReleaseMs(float milliseconds) noexcept {
    duckReleaseMs_ = std::clamp(milliseconds, 40.0f, 1200.0f);
}

void MixerFx::setDuckSourcePad(std::size_t pad) noexcept {
    duckSourcePad_ = std::min<std::size_t>(pad, kDuckSourcePadCount - 1);
}

void MixerFx::triggerDuck() noexcept {
    const auto attackFrames = static_cast<std::uint32_t>(std::lround(
        0.001f * duckAttackMs_ * static_cast<float>(sampleRate_)));
    if (attackFrames == 0) {
        duckEnvelope_ = 1.0f;
        duckAttackFramesRemaining_ = 0;
        duckAttackStep_ = 0.0f;
        return;
    }
    duckAttackFramesRemaining_ = std::max<std::uint32_t>(1, attackFrames);
    duckAttackStep_ = std::max(0.0f, 1.0f - duckEnvelope_) /
                      static_cast<float>(duckAttackFramesRemaining_);
}

bool MixerFx::triggerDuckFromPad(std::size_t pad) noexcept {
    if (pad != duckSourcePad_) return false;
    triggerDuck();
    return true;
}

void MixerFx::rebuildDelayBuffer() {
    const auto frames = static_cast<std::size_t>(std::ceil(static_cast<double>(sampleRate_) * kMaxDelaySeconds)) + 2;
    delayBuffer_.assign(std::max<std::size_t>(frames, 4), 0.0f);
    delayWrite_ = 0;
    delayTailFrames_ = 0;
}

void MixerFx::reset() noexcept {
    for (std::size_t c = 0; c < kChannelCount; ++c) muteGain_[c] = channels_[c].muted ? 0.0f : 1.0f;
    filterState_.fill(0.0f);
    compressorState_.fill(DynamicsState{});
    masterState_ = DynamicsState{};
    std::fill(delayBuffer_.begin(), delayBuffer_.end(), 0.0f);
    delayWrite_ = 0;
    delayTailFrames_ = 0;
    lofiHeld_ = 0.0f;
    lofiHoldCounter_ = 0;
    duckEnvelope_ = 0.0f;
    duckAttackFramesRemaining_ = 0;
    duckAttackStep_ = 0.0f;
}

float MixerFx::processCompressor(float sample, float amount, DynamicsState& state) noexcept {
    amount = clamp01(amount);
    if (amount <= 0.0001f) return sample;

    const float absSample = std::abs(sample);
    const float attackMs = 4.0f + (1.0f - amount) * 10.0f;
    const float releaseMs = 90.0f + amount * 170.0f;
    const float attackCoeff = std::exp(-1.0f / (0.001f * attackMs * static_cast<float>(sampleRate_)));
    const float releaseCoeff = std::exp(-1.0f / (0.001f * releaseMs * static_cast<float>(sampleRate_)));
    if (absSample > state.envelope)
        state.envelope = attackCoeff * state.envelope + (1.0f - attackCoeff) * absSample;
    else
        state.envelope = releaseCoeff * state.envelope + (1.0f - releaseCoeff) * absSample;

    const float thresholdDb = -7.0f - amount * 23.0f;
    const float threshold = dbToLinear(thresholdDb);
    const float ratio = 1.0f + amount * 7.0f;
    float targetGain = 1.0f;
    if (state.envelope > threshold && state.envelope > 1e-9f) {
        const float compressed = threshold * std::pow(state.envelope / threshold, 1.0f / ratio);
        targetGain = compressed / state.envelope;
    }

    const float gainAttack = std::exp(-1.0f / (0.001f * 3.0f * static_cast<float>(sampleRate_)));
    const float gainRelease = std::exp(-1.0f / (0.001f * 120.0f * static_cast<float>(sampleRate_)));
    const float coeff = targetGain < state.gain ? gainAttack : gainRelease;
    state.gain = coeff * state.gain + (1.0f - coeff) * targetGain;

    const float makeup = dbToLinear(amount * 4.0f);
    return sample * state.gain * makeup;
}

float MixerFx::processMasterCompressor(float sample) noexcept {
    return processCompressor(sample, masterCompressor_, masterState_);
}

float MixerFx::delaySeconds(float bpm) const noexcept {
    bpm = std::max(kMinBpm, bpm);
    const float quarter = 60.0f / bpm;
    float seconds = quarter * 0.5f;
    switch (delayMode_) {
        case DelayMode::Room: seconds = 0.085f; break;
        case DelayMode::Slap: seconds = 0.120f; break;
        case DelayMode::Eighth: seconds = quarter * 0.5f; break;
        case DelayMode::EighthDotted: seconds = quarter * 0.75f; break;
        case DelayMode::Sixteenth: seconds = quarter * 0.25f; break;
        case DelayMode::SixteenthTriplet: seconds = quarter / 6.0f; break;
        case DelayMode::Count: break;
    }
    return std::clamp(seconds, 0.02f, kMaxDelaySeconds);
}

float MixerFx::processLofi(float sample) noexcept {
    const float amount = clamp01(lofiCharacter_);
    const int bits = std::clamp(16 - static_cast<int>(std::lround(amount * 11.0f)), 4, 16);
    const std::uint32_t hold = 1U + static_cast<std::uint32_t>(std::lround(amount * 9.0f));
    if (lofiHoldCounter_ == 0) {
        const float levels = static_cast<float>((1U << std::min(bits - 1, 15)) - 1U);
        lofiHeld_ = levels > 0.0f ? std::round(std::clamp(sample, -1.0f, 1.0f) * levels) / levels : sample;
        lofiHoldCounter_ = hold - 1U;
    } else {
        --lofiHoldCounter_;
    }
    // A small amount of soft drive makes the send useful before it becomes obviously crushed.
    const float drive = 1.0f + amount * 1.8f;
    return std::tanh(lofiHeld_ * drive) / std::tanh(drive);
}

void MixerFx::process(const std::array<float*, kChannelCount>& inputs,
                      float* output,
                      std::size_t frames,
                      float bpm) noexcept {
    if (output == nullptr || frames == 0) return;

    std::array<float, kChannelCount> filterAlpha{};
    std::array<bool, kChannelCount> lowPass{};
    std::array<bool, kChannelCount> highPass{};
    bool delayHasSend = false;
    bool lofiHasSend = false;
    for (std::size_t c = 0; c < kChannelCount; ++c) {
        const float f = std::clamp(channels_[c].filter, -1.0f, 1.0f);
        if (f < -0.001f) {
            const float depth = -f;
            const float cutoff = 18000.0f * std::pow(250.0f / 18000.0f, depth);
            filterAlpha[c] = 1.0f - std::exp(-2.0f * kPi * cutoff / static_cast<float>(sampleRate_));
            lowPass[c] = true;
        } else if (f > 0.001f) {
            const float depth = f;
            const float cutoff = 20.0f * std::pow(5000.0f / 20.0f, depth);
            filterAlpha[c] = 1.0f - std::exp(-2.0f * kPi * cutoff / static_cast<float>(sampleRate_));
            highPass[c] = true;
        }
        const bool audibleOrFading = !channels_[c].muted || muteGain_[c] > 0.0001f;
        if (audibleOrFading) {
            delayHasSend = delayHasSend || channels_[c].delaySend > 0.0001f;
            lofiHasSend = lofiHasSend || channels_[c].lofiSend > 0.0001f;
        }
    }

    const float duckCoeff = std::exp(-1.0f / (0.001f * duckReleaseMs_ * static_cast<float>(sampleRate_)));
    // Tiny de-click ramp: performance mutes feel immediate without hard-cutting
    // a non-zero waveform sample. This is deliberately cheap enough for hardware.
    const float muteCoeff = std::exp(-1.0f / (0.003f * static_cast<float>(sampleRate_)));
    const std::size_t delayFrames = std::clamp<std::size_t>(
        static_cast<std::size_t>(std::lround(delaySeconds(bpm) * static_cast<float>(sampleRate_))),
        1, delayBuffer_.size() - 1);
    const bool runDelay = delayHasSend || delayTailFrames_ > 0;

    for (std::size_t frame = 0; frame < frames; ++frame) {
        if (duckAttackFramesRemaining_ > 0) {
            duckEnvelope_ = std::min(1.0f, duckEnvelope_ + duckAttackStep_);
            --duckAttackFramesRemaining_;
            if (duckAttackFramesRemaining_ == 0) {
                duckEnvelope_ = 1.0f;
                duckAttackStep_ = 0.0f;
            }
        } else {
            duckEnvelope_ *= duckCoeff;
            if (duckEnvelope_ < 1e-5f) duckEnvelope_ = 0.0f;
        }

        float dry = 0.0f;
        float delayInput = 0.0f;
        float lofiInput = 0.0f;

        for (std::size_t c = 0; c < kChannelCount; ++c) {
            float sample = inputs[c] != nullptr ? inputs[c][frame] : 0.0f;
            if (lowPass[c]) {
                filterState_[c] += filterAlpha[c] * (sample - filterState_[c]);
                sample = filterState_[c];
            } else if (highPass[c]) {
                filterState_[c] += filterAlpha[c] * (sample - filterState_[c]);
                sample -= filterState_[c];
            } else {
                // Track the signal quietly so switching the filter on does not begin from stale DC.
                filterState_[c] += 0.08f * (sample - filterState_[c]);
            }

            sample = processCompressor(sample, channels_[c].compressor, compressorState_[c]);
            const float duckDepth = clamp01(channels_[c].duck);
            const float duckGain = 1.0f - duckEnvelope_ * duckDepth * 0.88f;
            sample *= std::max(0.08f, duckGain);

            const float muteTarget = channels_[c].muted ? 0.0f : 1.0f;
            muteGain_[c] = muteCoeff * muteGain_[c] + (1.0f - muteCoeff) * muteTarget;
            sample *= muteGain_[c];

            dry += sample;
            delayInput += sample * clamp01(channels_[c].delaySend);
            lofiInput += sample * clamp01(channels_[c].lofiSend);
        }

        float delayWet = 0.0f;
        if (runDelay) {
            const std::size_t read = (delayWrite_ + delayBuffer_.size() - delayFrames) % delayBuffer_.size();
            delayWet = delayBuffer_[read];
            // Gentle damping in the feedback path gives ROOM/SLAP more space-like behaviour.
            const float feedbackSample = std::tanh(delayWet * 0.88f);
            delayBuffer_[delayWrite_] = delayInput + feedbackSample * delayFeedback_;
            delayWrite_ = (delayWrite_ + 1) % delayBuffer_.size();
            if (std::abs(delayInput) > 1e-5f || std::abs(delayWet) > 1e-4f)
                delayTailFrames_ = static_cast<std::size_t>(sampleRate_); // hold long enough to reach the next max-length repeat
            else if (delayTailFrames_ > 0)
                --delayTailFrames_;
        }

        const float lofiWet = lofiHasSend ? processLofi(lofiInput) : 0.0f;
        const float mixed = dry + delayWet * delayReturn_ + lofiWet * lofiReturn_;
        output[frame] += processMasterCompressor(mixed);

    }

    if (!delayHasSend && delayTailFrames_ == 0 && runDelay) {
        std::fill(delayBuffer_.begin(), delayBuffer_.end(), 0.0f);
        delayWrite_ = 0;
    }
}

} // namespace fm1
