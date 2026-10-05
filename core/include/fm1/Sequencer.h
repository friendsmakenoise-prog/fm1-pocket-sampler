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
    static constexpr std::uint16_t kMinGatePercent = 10;
    // 6400% = 64 visible steps. This lets recorded phrases span the entire
    // maximum pattern while keeping the compact 16-bit gate representation.
    static constexpr std::uint16_t kMaxGatePercent = 6400;

    bool active = false;
    std::uint8_t sliceIndex = 0;
    std::uint8_t velocity = 127;
    std::array<std::uint8_t, kMaxPolyNotes> notes{};
    std::uint8_t noteCount = 0;
    // 100% = one lane step. Printed ARP events use 10-200%; v0.8.0 step
    // events can reach 6400% so live FM recording retains held-note phrases.
    std::uint16_t gatePercent = 75;
    // FREE-recorded events retain both a display-friendly signed offset and
    // the raw transport tick captured at performance time. The raw tick means
    // changing this track's grid later does not move the performance before
    // APPLY Q is pressed.
    std::int16_t timingTicks = 0;
    std::uint16_t rawTick = 0;
    bool freeTiming = false;
};

// Tick-resolution note events are used by the printed FM arpeggiator. They are
// intentionally separate from the 64 visible step cells: an arp can generate
// 1/32 notes while the FM lane is displayed/edited on a coarser grid.
struct TickNoteEvent {
    bool active = false;
    std::uint16_t tick = 0;
    std::uint16_t unitTicks = 24; // rhythmic unit used for gate percentage
    std::uint16_t gatePercent = 75;
    std::uint8_t velocity = 127;
    std::array<std::uint8_t, StepEvent::kMaxPolyNotes> notes{};
    std::uint8_t noteCount = 0;
};

class TickNoteLane {
public:
    // Worst case for the current UI: 64 x 1/8 steps = 3072 ticks; at 1/32
    // that is exactly 256 generated notes.
    static constexpr std::size_t kMaxEvents = 256;

    void clearAll() noexcept;
    [[nodiscard]] std::size_t size() const noexcept { return size_; }
    [[nodiscard]] const TickNoteEvent& event(std::size_t index) const noexcept;
    [[nodiscard]] TickNoteEvent& eventMutable(std::size_t index) noexcept;

    // Insert/replace at an exact pattern tick. Events stay sorted by tick so
    // playback and note-edit navigation are deterministic without allocation.
    bool upsert(std::uint16_t tick, std::uint16_t unitTicks,
                const std::array<std::uint8_t, StepEvent::kMaxPolyNotes>& notes,
                std::size_t noteCount, std::uint8_t velocity,
                std::uint16_t gatePercent) noexcept;
    bool upsertSingle(std::uint16_t tick, std::uint16_t unitTicks,
                      std::uint8_t midiNote, std::uint8_t velocity,
                      std::uint16_t gatePercent) noexcept;
    void erase(std::size_t index) noexcept;
    void eraseRange(std::uint16_t beginTick, std::uint16_t endTick) noexcept;
    [[nodiscard]] bool canDoublePattern(std::uint16_t periodTicks) const noexcept;
    bool doublePattern(std::uint16_t periodTicks) noexcept;
    void halvePattern(std::uint16_t newPeriodTicks) noexcept;

private:
    std::array<TickNoteEvent, kMaxEvents> events_{};
    std::size_t size_ = 0;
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
                      std::uint16_t gatePercent = 75, std::int16_t timingTicks = 0,
                      bool freeTiming = false, std::uint16_t rawTick = 0) noexcept;
    void setEventGatePercent(std::size_t step, int percent) noexcept;
    void setEventVelocity(std::size_t step, int velocity) noexcept;
    void clearEvent(std::size_t step) noexcept;
    void clearAll() noexcept;
    [[nodiscard]] const StepEvent& event(std::size_t step) const noexcept;
    [[nodiscard]] bool canDoublePattern() const noexcept;
    bool doublePattern() noexcept;
    bool halvePattern() noexcept;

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
    static constexpr std::size_t kTrackCount = 5;
    static constexpr std::size_t kSynthTrack = 3;
    static constexpr std::size_t kDrumTrack = 4;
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
    [[nodiscard]] TickNoteLane& synthTickLane() noexcept { return synthTickLane_; }
    [[nodiscard]] const TickNoteLane& synthTickLane() const noexcept { return synthTickLane_; }

    double framesPerTick(std::uint32_t sampleRate) const noexcept;
    double framesPerStep(std::uint32_t sampleRate, std::size_t trackIndex) const noexcept;
    [[nodiscard]] std::uint64_t patternTicks(std::size_t trackIndex) const noexcept;
    [[nodiscard]] std::uint64_t gridStepTick(std::size_t trackIndex, std::size_t step) const noexcept;
    [[nodiscard]] std::uint64_t eventTick(std::size_t trackIndex, std::size_t step,
                                          const StepEvent& event) const noexcept;
    [[nodiscard]] std::size_t nearestGridStep(std::size_t trackIndex, double patternTick) const noexcept;
    [[nodiscard]] std::size_t nearestStraightStep(std::size_t trackIndex, double patternTick) const noexcept;
    [[nodiscard]] std::int16_t freeTimingOffset(std::size_t trackIndex, std::size_t step,
                                                double patternTick) const noexcept;

    QuantizeResult quantizeTrack(std::size_t trackIndex) noexcept;
    [[nodiscard]] bool canDoubleTrackPattern(std::size_t trackIndex) const noexcept;
    bool doubleTrackPattern(std::size_t trackIndex) noexcept;
    bool halveTrackPattern(std::size_t trackIndex) noexcept;

private:
    [[nodiscard]] static double circularDistance(double a, double b, double period) noexcept;
    [[nodiscard]] static double signedCircularDelta(double value, double reference, double period) noexcept;

    std::array<SequenceTrack, kTrackCount> tracks_{};
    TickNoteLane synthTickLane_{};
    float bpm_ = 90.0f;
};

} // namespace fm1
