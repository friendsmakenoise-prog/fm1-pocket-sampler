#pragma once

#include <array>
#include <cstddef>
#include <cstdint>
#include <vector>

namespace fm1 {

enum class DelayMode : std::uint8_t {
    Room = 0,
    Slap,
    Eighth,
    EighthDotted,
    Sixteenth,
    SixteenthTriplet,
    Count
};

struct ChannelFxSettings {
    // Performance mute happens before the shared FX sends. Existing delay tails
    // are therefore allowed to decay naturally after a channel is muted.
    bool muted = false;
    // -1 = dark low-pass, 0 = open/bypass, +1 = progressively steeper high-pass.
    float filter = 0.0f;
    // 0..1 macro amount. Internally controls threshold, ratio and modest makeup.
    float compressor = 0.0f;
    // 0..1 depth of the event-driven kick duck envelope.
    float duck = 0.0f;
    // Shared send amounts. A zero send means the corresponding processor sleeps.
    float delaySend = 0.0f;
    float lofiSend = 0.0f;
    // Reserved now so project/session format does not need another channel rewrite.
    float fxSend3 = 0.0f;
};

class MixerFx {
public:
    static constexpr std::size_t kChannelCount = 5; // A / B / C / FM / DR
    static constexpr std::size_t kDuckSourcePadCount = 16;

    explicit MixerFx(std::uint32_t sampleRate = 44100);

    void setSampleRate(std::uint32_t sampleRate);
    [[nodiscard]] std::uint32_t sampleRate() const noexcept { return sampleRate_; }

    [[nodiscard]] ChannelFxSettings& channel(std::size_t index) noexcept;
    [[nodiscard]] const ChannelFxSettings& channel(std::size_t index) const noexcept;

    void setMasterCompressor(float amount) noexcept;
    [[nodiscard]] float masterCompressor() const noexcept { return masterCompressor_; }

    void setDelayMode(DelayMode mode) noexcept { delayMode_ = mode; }
    [[nodiscard]] DelayMode delayMode() const noexcept { return delayMode_; }
    [[nodiscard]] const char* delayModeLabel() const noexcept;
    void setDelayFeedback(float amount) noexcept;
    [[nodiscard]] float delayFeedback() const noexcept { return delayFeedback_; }
    void setDelayReturn(float amount) noexcept;
    [[nodiscard]] float delayReturn() const noexcept { return delayReturn_; }

    void setLofiCharacter(float amount) noexcept;
    [[nodiscard]] float lofiCharacter() const noexcept { return lofiCharacter_; }
    void setLofiReturn(float amount) noexcept;
    [[nodiscard]] float lofiReturn() const noexcept { return lofiReturn_; }

    void setDuckAttackMs(float milliseconds) noexcept;
    [[nodiscard]] float duckAttackMs() const noexcept { return duckAttackMs_; }
    void setDuckReleaseMs(float milliseconds) noexcept;
    [[nodiscard]] float duckReleaseMs() const noexcept { return duckReleaseMs_; }
    void setDuckSourcePad(std::size_t pad) noexcept;
    [[nodiscard]] std::size_t duckSourcePad() const noexcept { return duckSourcePad_; }
    void triggerDuck() noexcept;
    bool triggerDuckFromPad(std::size_t pad) noexcept;
    [[nodiscard]] float duckEnvelope() const noexcept { return duckEnvelope_; }

    void reset() noexcept;

    // Inputs are already source-levelled A/B/C/FM/DR buses. The processor applies
    // per-channel inserts, event-driven ducking, two shared send returns and the
    // master compressor, then ADDS the result to output.
    void process(const std::array<float*, kChannelCount>& inputs,
                 float* output,
                 std::size_t frames,
                 float bpm) noexcept;

private:
    struct DynamicsState {
        float envelope = 0.0f;
        float gain = 1.0f;
    };

    [[nodiscard]] float processCompressor(float sample, float amount, DynamicsState& state) noexcept;
    [[nodiscard]] float processMasterCompressor(float sample) noexcept;
    [[nodiscard]] float delaySeconds(float bpm) const noexcept;
    [[nodiscard]] float processLofi(float sample) noexcept;
    void rebuildDelayBuffer();

    std::uint32_t sampleRate_ = 44100;
    std::array<ChannelFxSettings, kChannelCount> channels_{};
    std::array<float, kChannelCount> muteGain_{1.0f, 1.0f, 1.0f, 1.0f, 1.0f};
    std::array<float, kChannelCount> filterState_{};
    std::array<DynamicsState, kChannelCount> compressorState_{};
    DynamicsState masterState_{};

    float masterCompressor_ = 0.0f;

    DelayMode delayMode_ = DelayMode::Eighth;
    float delayFeedback_ = 0.32f;
    float delayReturn_ = 0.62f;
    std::vector<float> delayBuffer_{};
    std::size_t delayWrite_ = 0;
    std::size_t delayTailFrames_ = 0;

    float lofiCharacter_ = 0.62f;
    float lofiReturn_ = 0.70f;
    float lofiHeld_ = 0.0f;
    std::uint32_t lofiHoldCounter_ = 0;

    float duckEnvelope_ = 0.0f;
    float duckAttackMs_ = 10.0f;
    float duckReleaseMs_ = 120.0f;
    std::uint32_t duckAttackFramesRemaining_ = 0;
    float duckAttackStep_ = 0.0f;
    std::size_t duckSourcePad_ = 0;
};

} // namespace fm1
