#include "fm1/Sequencer.h"

#include <algorithm>
#include <array>
#include <cmath>
#include <limits>

namespace fm1 {
namespace {
const StepEvent kEmptyEvent{};
TickNoteEvent kEmptyTickEvent{};

std::uint64_t normalizeTick(long long tick, std::uint64_t period) noexcept {
    if (period == 0) return 0;
    const long long p = static_cast<long long>(period);
    long long value = tick % p;
    if (value < 0) value += p;
    return static_cast<std::uint64_t>(value);
}
}

void TickNoteLane::clearAll() noexcept {
    events_.fill(TickNoteEvent{});
    size_ = 0;
}

const TickNoteEvent& TickNoteLane::event(std::size_t index) const noexcept {
    return index < size_ ? events_[index] : kEmptyTickEvent;
}

TickNoteEvent& TickNoteLane::eventMutable(std::size_t index) noexcept {
    return index < size_ ? events_[index] : kEmptyTickEvent;
}

bool TickNoteLane::upsert(
    std::uint16_t tick, std::uint16_t unitTicks,
    const std::array<std::uint8_t, StepEvent::kMaxPolyNotes>& notes,
    std::size_t noteCount, std::uint8_t velocity, std::uint16_t gatePercent) noexcept {
    noteCount = std::min<std::size_t>(noteCount, StepEvent::kMaxPolyNotes);
    if (noteCount == 0) return false;

    std::size_t pos = 0;
    while (pos < size_ && events_[pos].tick < tick) ++pos;
    const bool replace = pos < size_ && events_[pos].tick == tick;
    if (!replace) {
        if (size_ >= kMaxEvents) return false;
        for (std::size_t i = size_; i > pos; --i) events_[i] = events_[i - 1];
        ++size_;
    }

    TickNoteEvent e{};
    e.active = true;
    e.tick = tick;
    e.unitTicks = std::max<std::uint16_t>(1, unitTicks);
    e.gatePercent = static_cast<std::uint16_t>(std::clamp<int>(gatePercent, 10, 200));
    e.velocity = static_cast<std::uint8_t>(std::clamp<int>(velocity, 1, 127));
    e.noteCount = static_cast<std::uint8_t>(noteCount);
    for (std::size_t i = 0; i < noteCount; ++i) e.notes[i] = notes[i];
    events_[pos] = e;
    return true;
}

bool TickNoteLane::upsertSingle(std::uint16_t tick, std::uint16_t unitTicks,
                                std::uint8_t midiNote, std::uint8_t velocity,
                                std::uint16_t gatePercent) noexcept {
    std::array<std::uint8_t, StepEvent::kMaxPolyNotes> notes{};
    notes[0] = static_cast<std::uint8_t>(std::min<int>(midiNote, 127));
    return upsert(tick, unitTicks, notes, 1, velocity, gatePercent);
}

void TickNoteLane::erase(std::size_t index) noexcept {
    if (index >= size_) return;
    for (std::size_t i = index + 1; i < size_; ++i) events_[i - 1] = events_[i];
    if (size_ > 0) --size_;
    events_[size_] = TickNoteEvent{};
}

void TickNoteLane::eraseRange(std::uint16_t beginTick, std::uint16_t endTick) noexcept {
    if (endTick <= beginTick) return;
    std::size_t i = 0;
    while (i < size_) {
        const auto tick = events_[i].tick;
        if (tick >= beginTick && tick < endTick) erase(i);
        else ++i;
    }
}

bool TickNoteLane::canDoublePattern(std::uint16_t periodTicks) const noexcept {
    if (periodTicks == 0) return false;
    std::size_t active = 0;
    for (std::size_t i = 0; i < size_; ++i) if (events_[i].active && events_[i].tick < periodTicks) ++active;
    return active <= kMaxEvents / 2;
}

bool TickNoteLane::doublePattern(std::uint16_t periodTicks) noexcept {
    if (!canDoublePattern(periodTicks)) return false;
    std::array<TickNoteEvent, kMaxEvents> next{};
    std::size_t count = 0;
    for (std::size_t i = 0; i < size_; ++i) {
        if (!events_[i].active || events_[i].tick >= periodTicks) continue;
        next[count++] = events_[i];
    }
    const std::size_t firstCount = count;
    for (std::size_t i = 0; i < firstCount; ++i) {
        auto copy = next[i];
        copy.tick = static_cast<std::uint16_t>(copy.tick + periodTicks);
        next[count++] = copy;
    }
    events_ = next;
    size_ = count;
    return true;
}

void TickNoteLane::halvePattern(std::uint16_t newPeriodTicks) noexcept {
    std::size_t out = 0;
    for (std::size_t i = 0; i < size_; ++i) {
        if (events_[i].active && events_[i].tick < newPeriodTicks) events_[out++] = events_[i];
    }
    for (std::size_t i = out; i < kMaxEvents; ++i) events_[i] = TickNoteEvent{};
    size_ = out;
}

void SequenceTrack::setLength(std::size_t steps) noexcept {
    length_ = std::clamp<std::size_t>(steps, 1, kMaxSteps);
}

void SequenceTrack::setEvent(std::size_t step, std::size_t sliceIndex, std::uint8_t velocity,
                             std::int16_t timingTicks, bool freeTiming,
                             std::uint16_t rawTick) noexcept {
    if (step >= kMaxSteps || sliceIndex >= 24) return;
    auto& event = events_[step];
    event = StepEvent{};
    event.active = true;
    event.sliceIndex = static_cast<std::uint8_t>(sliceIndex);
    event.velocity = std::clamp<std::uint8_t>(velocity, 1, 127);
    event.timingTicks = timingTicks;
    event.rawTick = freeTiming ? rawTick : 0;
    event.freeTiming = freeTiming;
}

void SequenceTrack::setPolyEvent(
    std::size_t step,
    const std::array<std::uint8_t, StepEvent::kMaxPolyNotes>& notes,
    std::size_t noteCount, std::uint8_t velocity, std::uint16_t gatePercent,
    std::int16_t timingTicks, bool freeTiming, std::uint16_t rawTick) noexcept {
    if (step >= kMaxSteps) return;
    auto& event = events_[step];
    event = StepEvent{};
    event.active = true;
    event.velocity = std::clamp<std::uint8_t>(velocity, 1, 127);
    event.gatePercent = static_cast<std::uint16_t>(std::clamp<int>(gatePercent, StepEvent::kMinGatePercent, StepEvent::kMaxGatePercent));
    event.noteCount = static_cast<std::uint8_t>(std::min<std::size_t>(noteCount, StepEvent::kMaxPolyNotes));
    for (std::size_t i = 0; i < event.noteCount; ++i)
        event.notes[i] = static_cast<std::uint8_t>(std::min<int>(notes[i], 127));
    if (event.noteCount == 0) {
        event.active = false;
        return;
    }
    event.sliceIndex = event.notes[0];
    event.timingTicks = timingTicks;
    event.rawTick = freeTiming ? rawTick : 0;
    event.freeTiming = freeTiming;
}

void SequenceTrack::setEventGatePercent(std::size_t step, int percent) noexcept {
    if (step >= kMaxSteps || !events_[step].active) return;
    events_[step].gatePercent = static_cast<std::uint16_t>(std::clamp(percent, static_cast<int>(StepEvent::kMinGatePercent), static_cast<int>(StepEvent::kMaxGatePercent)));
}

void SequenceTrack::setEventVelocity(std::size_t step, int velocity) noexcept {
    if (step >= kMaxSteps || !events_[step].active) return;
    events_[step].velocity = static_cast<std::uint8_t>(std::clamp(velocity, 1, 127));
}

void SequenceTrack::clearEvent(std::size_t step) noexcept {
    if (step >= kMaxSteps) return;
    events_[step] = StepEvent{};
}

void SequenceTrack::clearAll() noexcept {
    events_.fill(StepEvent{});
}

const StepEvent& SequenceTrack::event(std::size_t step) const noexcept {
    if (step >= kMaxSteps) return kEmptyEvent;
    return events_[step];
}

bool SequenceTrack::canDoublePattern() const noexcept {
    return length_ <= kMaxSteps / 2;
}

bool SequenceTrack::doublePattern() noexcept {
    if (!canDoublePattern()) return false;
    const std::size_t oldLength = length_;
    const auto tickOffset = static_cast<std::uint16_t>(oldLength * ticksPerStep());
    for (std::size_t i = 0; i < oldLength; ++i) {
        auto copy = events_[i];
        if (copy.active && copy.freeTiming) copy.rawTick = static_cast<std::uint16_t>(copy.rawTick + tickOffset);
        events_[oldLength + i] = copy;
    }
    length_ = oldLength * 2;
    return true;
}

bool SequenceTrack::halvePattern() noexcept {
    if (length_ <= 1 || (length_ % 2) != 0) return false;
    const std::size_t oldLength = length_;
    const std::size_t newLength = oldLength / 2;
    for (std::size_t i = newLength; i < oldLength; ++i) events_[i] = StepEvent{};
    length_ = newLength;
    return true;
}

std::uint32_t SequenceTrack::ticksPerStep() const noexcept {
    switch (grid_) {
        case GridResolution::Eighth: return 48;
        case GridResolution::Sixteenth: return 24;
        case GridResolution::ThirtySecond: return 12;
        case GridResolution::EighthTriplet: return 32;
        case GridResolution::SixteenthTriplet: return 16;
        case GridResolution::Count: break;
    }
    return 24;
}

const char* SequenceTrack::gridLabel() const noexcept {
    switch (grid_) {
        case GridResolution::Eighth: return "1/8";
        case GridResolution::Sixteenth: return "1/16";
        case GridResolution::ThirtySecond: return "1/32";
        case GridResolution::EighthTriplet: return "1/8T";
        case GridResolution::SixteenthTriplet: return "1/16T";
        case GridResolution::Count: break;
    }
    return "1/16";
}

void SequenceTrack::setSwing(float percent) noexcept {
    swingPercent_ = std::clamp(percent, kMinSwing, kMaxSwing);
}

bool SequenceTrack::swingApplies() const noexcept {
    return grid_ == GridResolution::Eighth || grid_ == GridResolution::Sixteenth ||
           grid_ == GridResolution::ThirtySecond;
}

std::int32_t SequenceTrack::swingDelayTicks(std::size_t step) const noexcept {
    if (!swingApplies() || (step % 2U) == 0U || swingPercent_ <= 50.0f) return 0;
    const double pairTicks = static_cast<double>(ticksPerStep()) * 2.0;
    const double delay = pairTicks * (static_cast<double>(swingPercent_) / 100.0 - 0.5);
    return static_cast<std::int32_t>(std::llround(delay));
}

void Sequencer::setBpm(float bpm) noexcept {
    bpm_ = std::clamp(bpm, kMinBpm, kMaxBpm);
}

void Sequencer::setGrid(std::size_t trackIndex, GridResolution gridValue) noexcept {
    track(trackIndex).setGrid(gridValue);
}

GridResolution Sequencer::grid(std::size_t trackIndex) const noexcept {
    return track(trackIndex).grid();
}

std::uint32_t Sequencer::ticksPerStep(std::size_t trackIndex) const noexcept {
    return track(trackIndex).ticksPerStep();
}

const char* Sequencer::gridLabel(std::size_t trackIndex) const noexcept {
    return track(trackIndex).gridLabel();
}

void Sequencer::setSwing(std::size_t trackIndex, float percent) noexcept {
    track(trackIndex).setSwing(percent);
}

float Sequencer::swing(std::size_t trackIndex) const noexcept {
    return track(trackIndex).swing();
}

bool Sequencer::swingApplies(std::size_t trackIndex) const noexcept {
    return track(trackIndex).swingApplies();
}

std::int32_t Sequencer::swingDelayTicks(std::size_t trackIndex, std::size_t step) const noexcept {
    return track(trackIndex).swingDelayTicks(step);
}

SequenceTrack& Sequencer::track(std::size_t index) noexcept {
    return tracks_[std::min<std::size_t>(index, kTrackCount - 1)];
}

const SequenceTrack& Sequencer::track(std::size_t index) const noexcept {
    return tracks_[std::min<std::size_t>(index, kTrackCount - 1)];
}

double Sequencer::framesPerTick(std::uint32_t sampleRate) const noexcept {
    if (sampleRate == 0 || bpm_ <= 0.0f) return 0.0;
    return static_cast<double>(sampleRate) * 60.0 /
           (static_cast<double>(bpm_) * static_cast<double>(kPpqn));
}

double Sequencer::framesPerStep(std::uint32_t sampleRate, std::size_t trackIndex) const noexcept {
    return framesPerTick(sampleRate) * static_cast<double>(ticksPerStep(trackIndex));
}

std::uint64_t Sequencer::patternTicks(std::size_t trackIndex) const noexcept {
    const auto& sequence = track(trackIndex);
    return static_cast<std::uint64_t>(sequence.length()) * sequence.ticksPerStep();
}

std::uint64_t Sequencer::gridStepTick(std::size_t trackIndex, std::size_t step) const noexcept {
    const auto& sequence = track(trackIndex);
    if (sequence.length() == 0) return 0;
    step %= sequence.length();
    const auto period = patternTicks(trackIndex);
    const long long straight = static_cast<long long>(step * static_cast<std::size_t>(sequence.ticksPerStep()));
    return normalizeTick(straight + sequence.swingDelayTicks(step), period);
}

std::uint64_t Sequencer::eventTick(std::size_t trackIndex, std::size_t step,
                                   const StepEvent& event) const noexcept {
    const auto period = patternTicks(trackIndex);
    if (period == 0) return 0;
    if (!event.freeTiming) return gridStepTick(trackIndex, step);
    // FREE performances are anchored to their captured raw transport tick, not
    // to the track's current grid. This lets the user change grid/swing and then
    // APPLY Q without the unquantized performance moving first.
    return normalizeTick(static_cast<long long>(event.rawTick), period);
}

double Sequencer::circularDistance(double a, double b, double period) noexcept {
    if (period <= 0.0) return 0.0;
    double d = std::fmod(std::abs(a - b), period);
    if (d < 0.0) d += period;
    return std::min(d, period - d);
}

double Sequencer::signedCircularDelta(double value, double reference, double period) noexcept {
    if (period <= 0.0) return 0.0;
    double d = std::fmod(value - reference, period);
    if (d > period * 0.5) d -= period;
    if (d < -period * 0.5) d += period;
    return d;
}

std::size_t Sequencer::nearestGridStep(std::size_t trackIndex, double patternTick) const noexcept {
    const auto& sequence = track(trackIndex);
    const auto length = sequence.length();
    const double period = static_cast<double>(patternTicks(trackIndex));
    if (length == 0 || period <= 0.0) return 0;
    patternTick = std::fmod(patternTick, period);
    if (patternTick < 0.0) patternTick += period;

    std::size_t best = 0;
    double bestDistance = std::numeric_limits<double>::max();
    for (std::size_t step = 0; step < length; ++step) {
        const double target = static_cast<double>(gridStepTick(trackIndex, step));
        const double distance = circularDistance(patternTick, target, period);
        if (distance < bestDistance) {
            bestDistance = distance;
            best = step;
        }
    }
    return best;
}

std::size_t Sequencer::nearestStraightStep(std::size_t trackIndex, double patternTick) const noexcept {
    const auto& sequence = track(trackIndex);
    const auto length = sequence.length();
    const double period = static_cast<double>(patternTicks(trackIndex));
    if (length == 0 || period <= 0.0) return 0;
    patternTick = std::fmod(patternTick, period);
    if (patternTick < 0.0) patternTick += period;

    std::size_t best = 0;
    double bestDistance = std::numeric_limits<double>::max();
    const double stepTicks = static_cast<double>(sequence.ticksPerStep());
    for (std::size_t step = 0; step < length; ++step) {
        const double target = static_cast<double>(step) * stepTicks;
        const double distance = circularDistance(patternTick, target, period);
        if (distance < bestDistance) {
            bestDistance = distance;
            best = step;
        }
    }
    return best;
}

std::int16_t Sequencer::freeTimingOffset(std::size_t trackIndex, std::size_t step,
                                         double patternTick) const noexcept {
    const auto& sequence = track(trackIndex);
    const double period = static_cast<double>(patternTicks(trackIndex));
    if (period <= 0.0) return 0;
    const double straight = static_cast<double>(step % sequence.length()) *
                            static_cast<double>(sequence.ticksPerStep());
    const long long rounded = std::llround(signedCircularDelta(patternTick, straight, period));
    return static_cast<std::int16_t>(std::clamp<long long>(rounded, -32768, 32767));
}

QuantizeResult Sequencer::quantizeTrack(std::size_t trackIndex) noexcept {
    QuantizeResult result{};
    auto& sequence = track(trackIndex);
    const std::size_t length = sequence.length();
    if (length == 0) return result;

    std::array<StepEvent, SequenceTrack::kMaxSteps> source{};
    for (std::size_t step = 0; step < SequenceTrack::kMaxSteps; ++step) {
        source[step] = sequence.event(step);
        if (step < length && source[step].active) ++result.activeBefore;
    }

    std::array<StepEvent, SequenceTrack::kMaxSteps> quantized{};
    std::array<double, SequenceTrack::kMaxSteps> bestDistance{};
    bestDistance.fill(std::numeric_limits<double>::max());
    const double period = static_cast<double>(patternTicks(trackIndex));

    for (std::size_t step = 0; step < length; ++step) {
        const auto& event = source[step];
        if (!event.active) continue;

        const double rawTick = static_cast<double>(eventTick(trackIndex, step, event));
        const std::size_t target = nearestGridStep(trackIndex, rawTick);
        const double targetTick = static_cast<double>(gridStepTick(trackIndex, target));
        const double distance = circularDistance(rawTick, targetTick, period);

        if (quantized[target].active) {
            ++result.collisions;
            if (distance >= bestDistance[target]) continue;
        }

        StepEvent snapped = event;
        snapped.timingTicks = 0;
        snapped.rawTick = 0;
        snapped.freeTiming = false;
        quantized[target] = snapped;
        bestDistance[target] = distance;
        if (event.freeTiming || target != step) ++result.moved;
    }

    sequence.clearAll();
    for (std::size_t step = 0; step < length; ++step) {
        const auto& event = quantized[step];
        if (!event.active) continue;
        if (event.noteCount > 0)
            sequence.setPolyEvent(step, event.notes, event.noteCount, event.velocity, event.gatePercent, 0, false, 0);
        else
            sequence.setEvent(step, event.sliceIndex, event.velocity, 0, false, 0);
        ++result.activeAfter;
    }
    // Preserve dormant events outside the current loop length. Shrinking a
    // pattern and quantizing it should not destroy material that would return
    // if the user later extends the length again.
    for (std::size_t step = length; step < SequenceTrack::kMaxSteps; ++step) {
        const auto& event = source[step];
        if (!event.active) continue;
        if (event.noteCount > 0)
            sequence.setPolyEvent(step, event.notes, event.noteCount, event.velocity, event.gatePercent,
                                  event.timingTicks, event.freeTiming, event.rawTick);
        else
            sequence.setEvent(step, event.sliceIndex, event.velocity, event.timingTicks,
                              event.freeTiming, event.rawTick);
    }
    return result;
}


bool Sequencer::canDoubleTrackPattern(std::size_t trackIndex) const noexcept {
    if (trackIndex >= kTrackCount || trackIndex == kDrumTrack) return false;
    const auto& sequence = tracks_[trackIndex];
    if (!sequence.canDoublePattern()) return false;
    if (trackIndex == kSynthTrack) {
        const auto period = static_cast<std::uint16_t>(patternTicks(trackIndex));
        if (!synthTickLane_.canDoublePattern(period)) return false;
    }
    return true;
}

bool Sequencer::doubleTrackPattern(std::size_t trackIndex) noexcept {
    if (!canDoubleTrackPattern(trackIndex)) return false;
    const auto oldPeriod = static_cast<std::uint16_t>(patternTicks(trackIndex));
    if (!tracks_[trackIndex].doublePattern()) return false;
    if (trackIndex == kSynthTrack && !synthTickLane_.doublePattern(oldPeriod)) return false;
    return true;
}

bool Sequencer::halveTrackPattern(std::size_t trackIndex) noexcept {
    if (trackIndex >= kTrackCount || trackIndex == kDrumTrack) return false;
    auto& sequence = tracks_[trackIndex];
    if (sequence.length() <= 1 || (sequence.length() % 2) != 0) return false;
    if (!sequence.halvePattern()) return false;
    if (trackIndex == kSynthTrack) {
        const auto newPeriod = static_cast<std::uint16_t>(patternTicks(trackIndex));
        synthTickLane_.halvePattern(newPeriod);
    }
    return true;
}

} // namespace fm1
