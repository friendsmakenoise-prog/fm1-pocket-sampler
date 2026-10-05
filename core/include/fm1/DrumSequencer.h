#pragma once

#include "fm1/Sequencer.h"

#include <array>
#include <cstddef>
#include <cstdint>

namespace fm1 {

struct DrumHitEvent {
    bool active = false;
    std::uint16_t tick = 0;
    std::uint8_t velocity = 127;
};

struct DrumQuantizeResult {
    std::size_t activeBefore = 0;
    std::size_t activeAfter = 0;
    std::size_t moved = 0;
    std::size_t collisions = 0;
};

class DrumLane {
public:
    static constexpr std::size_t kMaxEvents = 128;

    void clearAll() noexcept;
    [[nodiscard]] std::size_t size() const noexcept { return size_; }

    // Performance mute: keeps the lane pattern intact while suppressing
    // sequenced triggers. Manual pad audition remains a UI/runtime choice.
    void setMuted(bool muted) noexcept { muted_ = muted; }
    void toggleMuted() noexcept { muted_ = !muted_; }
    [[nodiscard]] bool muted() const noexcept { return muted_; }
    [[nodiscard]] const DrumHitEvent& event(std::size_t index) const noexcept;

    bool upsertTick(std::uint16_t tick, std::uint8_t velocity, std::uint64_t patternTicks) noexcept;
    bool eraseTick(std::uint16_t tick) noexcept;
    std::size_t eraseStep(std::size_t step, std::uint64_t patternTicks) noexcept;

    void setGrid(GridResolution grid) noexcept { grid_ = grid; }
    [[nodiscard]] GridResolution grid() const noexcept { return grid_; }
    [[nodiscard]] std::uint32_t ticksPerStep() const noexcept;
    [[nodiscard]] const char* gridLabel() const noexcept;

    void setSwing(float percent) noexcept;
    [[nodiscard]] float swing() const noexcept { return swingPercent_; }
    [[nodiscard]] bool swingApplies() const noexcept;
    [[nodiscard]] std::int32_t swingDelayTicks(std::size_t step) const noexcept;

    [[nodiscard]] std::size_t stepsForPattern(std::uint64_t patternTicks) const noexcept;
    [[nodiscard]] std::uint64_t gridStepTick(std::size_t step, std::uint64_t patternTicks) const noexcept;
    [[nodiscard]] std::size_t nearestGridStep(double patternTick, std::uint64_t patternTicks) const noexcept;
    [[nodiscard]] std::size_t nearestStraightStep(double patternTick, std::uint64_t patternTicks) const noexcept;
    [[nodiscard]] std::size_t currentStep(std::uint64_t patternTick, std::uint64_t patternTicks) const noexcept;
    [[nodiscard]] std::size_t eventCountInStep(std::size_t step, std::uint64_t patternTicks) const noexcept;
    [[nodiscard]] const DrumHitEvent* firstEventInStep(std::size_t step, std::uint64_t patternTicks) const noexcept;

    DrumQuantizeResult quantize(std::uint64_t patternTicks) noexcept;
    [[nodiscard]] bool canDoublePattern(std::uint64_t patternTicks) const noexcept;
    bool doublePattern(std::uint64_t patternTicks) noexcept;
    void halvePattern(std::uint64_t newPatternTicks) noexcept;

private:
    [[nodiscard]] static double circularDistance(double a, double b, double period) noexcept;
    [[nodiscard]] static std::uint16_t normalizeTick(std::uint64_t tick, std::uint64_t period) noexcept;

    std::array<DrumHitEvent, kMaxEvents> events_{};
    std::size_t size_ = 0;
    GridResolution grid_ = GridResolution::Sixteenth;
    float swingPercent_ = 50.0f;
    bool muted_ = false;
};

class DrumPattern {
public:
    static constexpr std::size_t kPadCount = 16;
    static constexpr std::size_t kMinBars = 1;
    static constexpr std::size_t kMaxBars = 4;
    static constexpr std::uint64_t kTicksPerBar = 4ULL * Sequencer::kPpqn;

    void setBars(std::size_t bars) noexcept;
    [[nodiscard]] std::size_t bars() const noexcept { return bars_; }
    [[nodiscard]] std::uint64_t patternTicks() const noexcept { return bars_ * kTicksPerBar; }

    [[nodiscard]] DrumLane& lane(std::size_t pad) noexcept;
    [[nodiscard]] const DrumLane& lane(std::size_t pad) const noexcept;
    [[nodiscard]] std::uint16_t muteMask() const noexcept;
    void setMuteMask(std::uint16_t mask) noexcept;

    void clearAll() noexcept;
    [[nodiscard]] bool canDoublePattern() const noexcept;
    bool doublePattern() noexcept;
    bool halvePattern() noexcept;

private:
    std::array<DrumLane, kPadCount> lanes_{};
    std::size_t bars_ = 1;
};

} // namespace fm1
