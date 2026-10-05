#include "fm1/DrumSequencer.h"

#include <algorithm>
#include <cmath>
#include <limits>

namespace fm1 {
namespace {
const DrumHitEvent kEmptyDrumHit{};
}

void DrumLane::clearAll() noexcept {
    events_.fill(DrumHitEvent{});
    size_ = 0;
}

const DrumHitEvent& DrumLane::event(std::size_t index) const noexcept {
    return index < size_ ? events_[index] : kEmptyDrumHit;
}

std::uint16_t DrumLane::normalizeTick(std::uint64_t tick, std::uint64_t period) noexcept {
    if (period == 0) return 0;
    return static_cast<std::uint16_t>(tick % period);
}

bool DrumLane::upsertTick(std::uint16_t tick, std::uint8_t velocity, std::uint64_t patternTicks) noexcept {
    if (patternTicks == 0) return false;
    tick = normalizeTick(tick, patternTicks);
    std::size_t pos = 0;
    while (pos < size_ && events_[pos].tick < tick) ++pos;
    const bool replace = pos < size_ && events_[pos].tick == tick;
    if (!replace) {
        if (size_ >= kMaxEvents) return false;
        for (std::size_t i = size_; i > pos; --i) events_[i] = events_[i - 1];
        ++size_;
    }
    events_[pos] = DrumHitEvent{true, tick, static_cast<std::uint8_t>(std::clamp<int>(velocity, 1, 127))};
    return true;
}

bool DrumLane::eraseTick(std::uint16_t tick) noexcept {
    for (std::size_t i = 0; i < size_; ++i) {
        if (events_[i].tick != tick) continue;
        for (std::size_t j = i + 1; j < size_; ++j) events_[j - 1] = events_[j];
        --size_;
        events_[size_] = DrumHitEvent{};
        return true;
    }
    return false;
}

std::size_t DrumLane::eraseStep(std::size_t step, std::uint64_t patternTicks) noexcept {
    const auto steps = stepsForPattern(patternTicks);
    if (steps == 0) return 0;
    step %= steps;
    const auto unit = static_cast<std::uint64_t>(ticksPerStep());
    const auto begin = static_cast<std::uint64_t>(step) * unit;
    const auto end = std::min<std::uint64_t>(patternTicks, begin + unit);
    std::size_t removed = 0;
    for (std::size_t i = 0; i < size_;) {
        const auto tick = static_cast<std::uint64_t>(events_[i].tick);
        if (tick >= begin && tick < end) {
            for (std::size_t j = i + 1; j < size_; ++j) events_[j - 1] = events_[j];
            --size_;
            events_[size_] = DrumHitEvent{};
            ++removed;
        } else {
            ++i;
        }
    }
    return removed;
}

std::uint32_t DrumLane::ticksPerStep() const noexcept {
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

const char* DrumLane::gridLabel() const noexcept {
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

void DrumLane::setSwing(float percent) noexcept {
    swingPercent_ = std::clamp(percent, SequenceTrack::kMinSwing, SequenceTrack::kMaxSwing);
}

bool DrumLane::swingApplies() const noexcept {
    return grid_ == GridResolution::Eighth || grid_ == GridResolution::Sixteenth ||
           grid_ == GridResolution::ThirtySecond;
}

std::int32_t DrumLane::swingDelayTicks(std::size_t step) const noexcept {
    if (!swingApplies() || (step % 2U) == 0U || swingPercent_ <= 50.0f) return 0;
    const double pairTicks = static_cast<double>(ticksPerStep()) * 2.0;
    const double delay = pairTicks * (static_cast<double>(swingPercent_) / 100.0 - 0.5);
    return static_cast<std::int32_t>(std::llround(delay));
}

std::size_t DrumLane::stepsForPattern(std::uint64_t patternTicks) const noexcept {
    const auto unit = static_cast<std::uint64_t>(ticksPerStep());
    if (unit == 0 || patternTicks == 0) return 1;
    return static_cast<std::size_t>(std::max<std::uint64_t>(1, patternTicks / unit));
}

std::uint64_t DrumLane::gridStepTick(std::size_t step, std::uint64_t patternTicks) const noexcept {
    if (patternTicks == 0) return 0;
    const auto steps = stepsForPattern(patternTicks);
    step %= steps;
    const long long straight = static_cast<long long>(step * static_cast<std::size_t>(ticksPerStep()));
    long long tick = straight + swingDelayTicks(step);
    const long long period = static_cast<long long>(patternTicks);
    tick %= period;
    if (tick < 0) tick += period;
    return static_cast<std::uint64_t>(tick);
}

double DrumLane::circularDistance(double a, double b, double period) noexcept {
    if (period <= 0.0) return 0.0;
    double d = std::fmod(std::abs(a - b), period);
    if (d < 0.0) d += period;
    return std::min(d, period - d);
}

std::size_t DrumLane::nearestGridStep(double patternTick, std::uint64_t patternTicks) const noexcept {
    const auto steps = stepsForPattern(patternTicks);
    const double period = static_cast<double>(patternTicks);
    if (steps == 0 || period <= 0.0) return 0;
    patternTick = std::fmod(patternTick, period);
    if (patternTick < 0.0) patternTick += period;
    std::size_t best = 0;
    double bestDistance = std::numeric_limits<double>::max();
    for (std::size_t step = 0; step < steps; ++step) {
        const double target = static_cast<double>(gridStepTick(step, patternTicks));
        const double distance = circularDistance(patternTick, target, period);
        if (distance < bestDistance) { bestDistance = distance; best = step; }
    }
    return best;
}

std::size_t DrumLane::nearestStraightStep(double patternTick, std::uint64_t patternTicks) const noexcept {
    const auto steps = stepsForPattern(patternTicks);
    const double period = static_cast<double>(patternTicks);
    if (steps == 0 || period <= 0.0) return 0;
    patternTick = std::fmod(patternTick, period);
    if (patternTick < 0.0) patternTick += period;
    const double unit = static_cast<double>(ticksPerStep());
    std::size_t best = 0;
    double bestDistance = std::numeric_limits<double>::max();
    for (std::size_t step = 0; step < steps; ++step) {
        const double target = static_cast<double>(step) * unit;
        const double distance = circularDistance(patternTick, target, period);
        if (distance < bestDistance) { bestDistance = distance; best = step; }
    }
    return best;
}

std::size_t DrumLane::currentStep(std::uint64_t patternTick, std::uint64_t patternTicks) const noexcept {
    const auto steps = stepsForPattern(patternTicks);
    if (steps == 0 || patternTicks == 0) return 0;
    patternTick %= patternTicks;
    std::size_t current = 0;
    for (std::size_t step = 0; step < steps; ++step) {
        if (gridStepTick(step, patternTicks) <= patternTick) current = step;
        else break;
    }
    return current;
}

std::size_t DrumLane::eventCountInStep(std::size_t step, std::uint64_t patternTicks) const noexcept {
    const auto unit = static_cast<std::uint64_t>(ticksPerStep());
    const auto steps = stepsForPattern(patternTicks);
    if (steps == 0 || patternTicks == 0) return 0;
    step %= steps;
    const auto begin = static_cast<std::uint64_t>(step) * unit;
    const auto end = std::min<std::uint64_t>(patternTicks, begin + unit);
    std::size_t count = 0;
    for (std::size_t i = 0; i < size_; ++i) {
        const auto tick = static_cast<std::uint64_t>(events_[i].tick);
        if (tick >= begin && tick < end) ++count;
    }
    return count;
}

const DrumHitEvent* DrumLane::firstEventInStep(std::size_t step, std::uint64_t patternTicks) const noexcept {
    const auto unit = static_cast<std::uint64_t>(ticksPerStep());
    const auto steps = stepsForPattern(patternTicks);
    if (steps == 0 || patternTicks == 0) return nullptr;
    step %= steps;
    const auto begin = static_cast<std::uint64_t>(step) * unit;
    const auto end = std::min<std::uint64_t>(patternTicks, begin + unit);
    for (std::size_t i = 0; i < size_; ++i) {
        const auto tick = static_cast<std::uint64_t>(events_[i].tick);
        if (tick >= begin && tick < end) return &events_[i];
    }
    return nullptr;
}

DrumQuantizeResult DrumLane::quantize(std::uint64_t patternTicks) noexcept {
    DrumQuantizeResult result{};
    result.activeBefore = size_;
    const auto source = events_;
    const auto sourceSize = size_;
    clearAll();
    for (std::size_t i = 0; i < sourceSize; ++i) {
        if (!source[i].active) continue;
        const auto step = nearestGridStep(source[i].tick, patternTicks);
        const auto target = static_cast<std::uint16_t>(gridStepTick(step, patternTicks));
        if (target != source[i].tick) ++result.moved;
        bool collision = false;
        for (std::size_t j = 0; j < size_; ++j) if (events_[j].tick == target) collision = true;
        if (collision) ++result.collisions;
        upsertTick(target, source[i].velocity, patternTicks);
    }
    result.activeAfter = size_;
    return result;
}

bool DrumLane::canDoublePattern(std::uint64_t patternTicks) const noexcept {
    if (patternTicks == 0) return false;
    std::size_t active = 0;
    for (std::size_t i = 0; i < size_; ++i)
        if (events_[i].active && events_[i].tick < patternTicks) ++active;
    return active <= kMaxEvents / 2;
}

bool DrumLane::doublePattern(std::uint64_t patternTicks) noexcept {
    if (!canDoublePattern(patternTicks)) return false;
    std::array<DrumHitEvent, kMaxEvents> next{};
    std::size_t count = 0;
    for (std::size_t i = 0; i < size_; ++i) {
        if (!events_[i].active || events_[i].tick >= patternTicks) continue;
        next[count++] = events_[i];
    }
    const std::size_t firstCount = count;
    for (std::size_t i = 0; i < firstCount; ++i) {
        auto copy = next[i];
        copy.tick = static_cast<std::uint16_t>(copy.tick + patternTicks);
        next[count++] = copy;
    }
    events_ = next;
    size_ = count;
    return true;
}

void DrumLane::halvePattern(std::uint64_t newPatternTicks) noexcept {
    std::size_t out = 0;
    for (std::size_t i = 0; i < size_; ++i) {
        if (events_[i].active && events_[i].tick < newPatternTicks) events_[out++] = events_[i];
    }
    for (std::size_t i = out; i < kMaxEvents; ++i) events_[i] = DrumHitEvent{};
    size_ = out;
}

void DrumPattern::setBars(std::size_t bars) noexcept {
    bars_ = std::clamp<std::size_t>(bars, kMinBars, kMaxBars);
}

DrumLane& DrumPattern::lane(std::size_t pad) noexcept {
    return lanes_[std::min<std::size_t>(pad, kPadCount - 1)];
}

const DrumLane& DrumPattern::lane(std::size_t pad) const noexcept {
    return lanes_[std::min<std::size_t>(pad, kPadCount - 1)];
}

std::uint16_t DrumPattern::muteMask() const noexcept {
    std::uint16_t mask = 0;
    for (std::size_t pad = 0; pad < lanes_.size(); ++pad)
        if (lanes_[pad].muted()) mask |= static_cast<std::uint16_t>(1U << pad);
    return mask;
}

void DrumPattern::setMuteMask(std::uint16_t mask) noexcept {
    for (std::size_t pad = 0; pad < lanes_.size(); ++pad)
        lanes_[pad].setMuted((mask & static_cast<std::uint16_t>(1U << pad)) != 0);
}

void DrumPattern::clearAll() noexcept {
    for (auto& laneValue : lanes_) laneValue.clearAll();
}

bool DrumPattern::canDoublePattern() const noexcept {
    if (bars_ * 2 > kMaxBars) return false;
    const auto period = patternTicks();
    for (const auto& laneValue : lanes_)
        if (!laneValue.canDoublePattern(period)) return false;
    return true;
}

bool DrumPattern::doublePattern() noexcept {
    if (!canDoublePattern()) return false;
    const auto oldPeriod = patternTicks();
    for (auto& laneValue : lanes_)
        if (!laneValue.doublePattern(oldPeriod)) return false;
    bars_ *= 2;
    return true;
}

bool DrumPattern::halvePattern() noexcept {
    if (bars_ <= 1 || (bars_ % 2) != 0) return false;
    bars_ /= 2;
    const auto newPeriod = patternTicks();
    for (auto& laneValue : lanes_) laneValue.halvePattern(newPeriod);
    return true;
}

} // namespace fm1
