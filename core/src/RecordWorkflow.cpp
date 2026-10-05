#include "fm1/RecordWorkflow.h"

#include <algorithm>
#include <cmath>

namespace fm1 {
namespace {

template <typename Enum>
Enum cycleEnum(Enum current, int delta, int count) noexcept {
    int value = static_cast<int>(current) + delta;
    while (value < 0) value += count;
    value %= count;
    return static_cast<Enum>(value);
}

} // namespace

void RecordWorkflow::cycleRecordMode(int delta) noexcept {
    recordMode_ = cycleEnum(recordMode_, delta, static_cast<int>(SequenceRecordMode::Count));
}

const char* RecordWorkflow::recordModeLabel() const noexcept {
    switch (recordMode_) {
        case SequenceRecordMode::Off: return "OFF";
        case SequenceRecordMode::Record: return "REC";
        case SequenceRecordMode::Overdub: return "OVR";
        case SequenceRecordMode::Wait: return "WAIT";
        case SequenceRecordMode::Count: break;
    }
    return "OFF";
}

void RecordWorkflow::cycleCountIn(int delta) noexcept {
    countInBars_ = cycleEnum(countInBars_, delta, static_cast<int>(CountInBars::Count));
}

const char* RecordWorkflow::countInLabel() const noexcept {
    switch (countInBars_) {
        case CountInBars::Off: return "OFF";
        case CountInBars::One: return "1 BAR";
        case CountInBars::Two: return "2 BAR";
        case CountInBars::Count: break;
    }
    return "OFF";
}

std::uint64_t RecordWorkflow::countInTicks() const noexcept {
    return static_cast<std::uint64_t>(static_cast<std::uint8_t>(countInBars_)) *
           4ULL * static_cast<std::uint64_t>(Sequencer::kPpqn);
}

void RecordWorkflow::cycleClickDivision(int delta) noexcept {
    clickDivision_ = cycleEnum(clickDivision_, delta, static_cast<int>(ClickDivision::Count));
}

const char* RecordWorkflow::clickDivisionLabel() const noexcept {
    switch (clickDivision_) {
        case ClickDivision::Quarter: return "1/4";
        case ClickDivision::Eighth: return "1/8";
        case ClickDivision::Sixteenth: return "1/16";
        case ClickDivision::EighthTriplet: return "1/8T";
        case ClickDivision::SixteenthTriplet: return "1/16T";
        case ClickDivision::Count: break;
    }
    return "1/4";
}

std::uint32_t RecordWorkflow::clickTicks() const noexcept {
    switch (clickDivision_) {
        case ClickDivision::Quarter: return Sequencer::kPpqn;
        case ClickDivision::Eighth: return Sequencer::kPpqn / 2U;
        case ClickDivision::Sixteenth: return Sequencer::kPpqn / 4U;
        case ClickDivision::EighthTriplet: return Sequencer::kPpqn / 3U;
        case ClickDivision::SixteenthTriplet: return Sequencer::kPpqn / 6U;
        case ClickDivision::Count: break;
    }
    return Sequencer::kPpqn;
}

bool RecordWorkflow::shouldAutoOverdub(SequenceRecordMode mode,
                                        std::uint64_t transportTick,
                                        std::uint64_t patternTicks) noexcept {
    return mode == SequenceRecordMode::Record && patternTicks > 0 && transportTick > 0 &&
           (transportTick % patternTicks) == 0;
}

std::uint16_t RecordWorkflow::heldGatePercent(double heldTicks, std::uint32_t unitTicks) noexcept {
    if (unitTicks == 0) return StepEvent::kMinGatePercent;
    const double percent = std::max(0.0, heldTicks) * 100.0 / static_cast<double>(unitTicks);
    const int rounded = static_cast<int>(std::lround(percent));
    return static_cast<std::uint16_t>(std::clamp(rounded,
        static_cast<int>(StepEvent::kMinGatePercent),
        static_cast<int>(StepEvent::kMaxGatePercent)));
}

} // namespace fm1
