#pragma once

#include "fm1/Sequencer.h"

#include <cstdint>

namespace fm1 {

enum class SequenceRecordMode : std::uint8_t { Off = 0, Record, Overdub, Wait, Count };
enum class CountInBars : std::uint8_t { Off = 0, One = 1, Two = 2, Count };
enum class ClickDivision : std::uint8_t {
    Quarter = 0,
    Eighth,
    Sixteenth,
    EighthTriplet,
    SixteenthTriplet,
    Count
};

class RecordWorkflow {
public:
    void setRecordMode(SequenceRecordMode mode) noexcept { recordMode_ = mode; }
    [[nodiscard]] SequenceRecordMode recordMode() const noexcept { return recordMode_; }
    void cycleRecordMode(int delta = 1) noexcept;
    [[nodiscard]] const char* recordModeLabel() const noexcept;

    void setCountInBars(CountInBars bars) noexcept { countInBars_ = bars; }
    [[nodiscard]] CountInBars countInBars() const noexcept { return countInBars_; }
    void cycleCountIn(int delta = 1) noexcept;
    [[nodiscard]] const char* countInLabel() const noexcept;
    [[nodiscard]] std::uint64_t countInTicks() const noexcept;

    void setClickDivision(ClickDivision division) noexcept { clickDivision_ = division; }
    [[nodiscard]] ClickDivision clickDivision() const noexcept { return clickDivision_; }
    void cycleClickDivision(int delta = 1) noexcept;
    [[nodiscard]] const char* clickDivisionLabel() const noexcept;
    [[nodiscard]] std::uint32_t clickTicks() const noexcept;

    [[nodiscard]] static bool shouldAutoOverdub(SequenceRecordMode mode,
                                                 std::uint64_t transportTick,
                                                 std::uint64_t patternTicks) noexcept;
    // Convert an actually-held note duration into the sequencer's compact
    // gate representation. The result is intentionally capped at one maximum
    // 64-step pattern (6400%) because the next loop retriggers the event.
    [[nodiscard]] static std::uint16_t heldGatePercent(double heldTicks,
                                                       std::uint32_t unitTicks) noexcept;

private:
    SequenceRecordMode recordMode_ = SequenceRecordMode::Off;
    CountInBars countInBars_ = CountInBars::Off;
    ClickDivision clickDivision_ = ClickDivision::Eighth;
};

} // namespace fm1
