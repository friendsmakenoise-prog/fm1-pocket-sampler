#pragma once

#include <array>
#include <cstddef>
#include <cstdint>

namespace fm1 {

enum class GridResolution : std::uint8_t {
    Eighth = 0,
    Sixteenth,
    ThirtySecond,
    EighthTriplet,
    SixteenthTriplet,
    Count
};

struct StepEvent {
    static constexpr std::size_t kMaxPolyNotes = 6;

    bool active = false;
    std::uint8_t sliceIndex = 0;
    std::uint8_t velocity = 127;
    std::array<std::uint8_t, kMaxPolyNotes> notes{};
    std::uint8_t noteCount = 0;
    std::uint8_t gatePercent = 75;
    // FREE-recorded events retain both a display-friendly signed offset and
    // the raw transport tick captured at performance time. The raw tick means
    // changing this track's grid later does not move the performance before
    // APPLY Q is pressed.
    std::int16_t timingTicks = 0;
    std::uint16_t rawTick = 0;
    bool freeTiming = false;
};

struct QuantizeResult {
    std::size_t activeBefore = 0;
    std::size_t activeAfter = 0;
    std::size_t moved = 0;
    std::size_t collisions = 0;
};

class SequenceTrack {
public:
    static constexpr std::size_t kMaxSteps = 64;
    static constexpr float kMinSwing = 50.0f;
    static constexpr float kMaxSwing = 75.0f;

    void setLength(std::size_t steps) noexcept;
    [[nodiscard]] std::size_t length() const noexcept { return length_; }

    void setEvent(std::size_t step, std::size_t sliceIndex, std::uint8_t velocity = 127,
                  std::int16_t timingTicks = 0, bool freeTiming = false,
                  std::uint16_t rawTick = 0) noexcept;
    void setPolyEvent(std::size_t step,
                      const std::array<std::uint8_t, StepEvent::kMaxPolyNotes>& notes,
                      std::size_t noteCount, std::uint8_t velocity = 127,
                      std::uint8_t gatePercent = 75, std::int16_t timingTicks = 0,
                      bool freeTiming = false, std::uint16_t rawTick = 0) noexcept;
    void clearEvent(std::size_t step) noexcept;
    void clearAll() noexcept;
    [[nodiscard]] const StepEvent& event(std::size_t step) const noexcept;

    void setMuted(bool muted) noexcept { muted_ = muted; }
    [[nodiscard]] bool muted() const noexcept { return muted_; }

    void setGrid(GridResolution grid) noexcept { grid_ = grid; }
    [[nodiscard]] GridResolution grid() const noexcept { return grid_; }
    [[nodiscard]] std::uint32_t ticksPerStep() const noexcept;
    [[nodiscard]] const char* gridLabel() const noexcept;

    void setSwing(float percent) noexcept;
    [[nodiscard]] float swing() const noexcept { return swingPercent_; }
    [[nodiscard]] bool swingApplies() const noexcept;
    [[nodiscard]] std::int32_t swingDelayTicks(std::size_t step) const noexcept;

private:
    std::array<StepEvent, kMaxSteps> events_{};
    std::size_t length_ = 16;
    bool muted_ = false;
    GridResolution grid_ = GridResolution::Sixteenth;
    float swingPercent_ = 50.0f;
};

class Sequencer {
public:
    static constexpr std::size_t kTrackCount = 4;
    static constexpr float kMinBpm = 40.0f;
    static constexpr float kMaxBpm = 240.0f;
    static constexpr std::uint32_t kPpqn = 96;
    static constexpr float kMinSwing = SequenceTrack::kMinSwing;
    static constexpr float kMaxSwing = SequenceTrack::kMaxSwing;

    void setBpm(float bpm) noexcept;
    [[nodiscard]] float bpm() const noexcept { return bpm_; }

    void setGrid(std::size_t trackIndex, GridResolution grid) noexcept;
    [[nodiscard]] GridResolution grid(std::size_t trackIndex) const noexcept;
    [[nodiscard]] std::uint32_t ticksPerStep(std::size_t trackIndex) const noexcept;
    [[nodiscard]] const char* gridLabel(std::size_t trackIndex) const noexcept;

    void setSwing(std::size_t trackIndex, float percent) noexcept;
    [[nodiscard]] float swing(std::size_t trackIndex) const noexcept;
    [[nodiscard]] bool swingApplies(std::size_t trackIndex) const noexcept;
    [[nodiscard]] std::int32_t swingDelayTicks(std::size_t trackIndex, std::size_t step) const noexcept;

    [[nodiscard]] SequenceTrack& track(std::size_t index) noexcept;
    [[nodiscard]] const SequenceTrack& track(std::size_t index) const noexcept;

    [[nodiscard]] double framesPerTick(std::uint32_t sampleRate) const noexcept;
    [[nodiscard]] double framesPerStep(std::uint32_t sampleRate, std::size_t trackIndex) const noexcept;
    [[nodiscard]] std::uint64_t patternTicks(std::size_t trackIndex) const noexcept;
    [[nodiscard]] std::uint64_t gridStepTick(std::size_t trackIndex, std::size_t step) const noexcept;
    [[nodiscard]] std::uint64_t eventTick(std::size_t trackIndex, std::size_t step,
                                          const StepEvent& event) const noexcept;
    [[nodiscard]] std::size_t nearestGridStep(std::size_t trackIndex, double patternTick) const noexcept;
    [[nodiscard]] std::size_t nearestStraightStep(std::size_t trackIndex, double patternTick) const noexcept;
    [[nodiscard]] std::int16_t freeTimingOffset(std::size_t trackIndex, std::size_t step,
                                                double patternTick) const noexcept;

    QuantizeResult quantizeTrack(std::size_t trackIndex) noexcept;

private:
    [[nodiscard]] static double circularDistance(double a, double b, double period) noexcept;
    [[nodiscard]] static double signedCircularDelta(double value, double reference, double period) noexcept;

    std::array<SequenceTrack, kTrackCount> tracks_{};
    float bpm_ = 90.0f;
};

} // namespace fm1
