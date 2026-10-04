#pragma once

#include <cstddef>
#include <cstdint>

namespace fm1 {

enum class PlaybackMode : uint8_t {
    OneShot,
    Gate,
    Loop
};

struct Slice {
    std::size_t startFrame = 0;
    std::size_t endFrame = 0; // exclusive
    float gain = 1.0f;
    float semitones = 0.0f;
    PlaybackMode mode = PlaybackMode::OneShot;
    // 0 = no choke. Matching non-zero groups cut each other when a new
    // slice is triggered. This is primarily used by the v0.6 drum engine for
    // closed/open hi-hats, but stays generic enough for future sampler use.
    std::uint8_t chokeGroup = 0;

    [[nodiscard]] bool valid() const noexcept { return endFrame > startFrame; }
};

} // namespace fm1
