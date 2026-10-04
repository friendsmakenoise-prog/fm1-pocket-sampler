#include "fm1/SynthPerformance.h"

#include <algorithm>

namespace fm1 {
namespace {

using IntervalSet = std::array<int, NoteSet::kMaxNotes>;

struct ChordShape {
    IntervalSet intervals{};
    std::size_t count = 1;
};

ChordShape shapeFor(ChordType type) noexcept {
    switch (type) {
        case ChordType::Single: return {{{0, 0, 0, 0, 0, 0}}, 1};
        case ChordType::Major:  return {{{0, 4, 7, 0, 0, 0}}, 3};
        case ChordType::Minor:  return {{{0, 3, 7, 0, 0, 0}}, 3};
        case ChordType::Dom7:   return {{{0, 4, 7, 10, 0, 0}}, 4};
        case ChordType::Maj7:   return {{{0, 4, 7, 11, 0, 0}}, 4};
        case ChordType::Min7:   return {{{0, 3, 7, 10, 0, 0}}, 4};
        case ChordType::Sus2:   return {{{0, 2, 7, 0, 0, 0}}, 3};
        case ChordType::Sus4:   return {{{0, 5, 7, 0, 0, 0}}, 3};
        case ChordType::Octave: return {{{0, 12, 0, 0, 0, 0}}, 2};
        case ChordType::User:
        case ChordType::Count: break;
    }
    return {{{0, 0, 0, 0, 0, 0}}, 1};
}

} // namespace

const char* SynthPerformance::modeLabel() const noexcept {
    switch (mode_) {
        case SynthPlayMode::Poly: return "POLY";
        case SynthPlayMode::Mono: return "MONO";
        case SynthPlayMode::Chord: return "CHORD";
        case SynthPlayMode::Arp: return "ARP";
        case SynthPlayMode::Count: break;
    }
    return "POLY";
}

const char* SynthPerformance::chordLabel() const noexcept {
    switch (chordType_) {
        case ChordType::Single: return "SINGLE";
        case ChordType::Major: return "MAJOR";
        case ChordType::Minor: return "MINOR";
        case ChordType::Dom7: return "7";
        case ChordType::Maj7: return "MAJ7";
        case ChordType::Min7: return "MIN7";
        case ChordType::Sus2: return "SUS2";
        case ChordType::Sus4: return "SUS4";
        case ChordType::Octave: return "OCT";
        case ChordType::User: return "USER";
        case ChordType::Count: break;
    }
    return "SINGLE";
}

const char* SynthPerformance::arpPatternLabel() const noexcept {
    switch (arpPattern_) {
        case ArpPattern::Up: return "UP";
        case ArpPattern::Down: return "DOWN";
        case ArpPattern::UpDown: return "UPDN";
        case ArpPattern::Random: return "RND";
        case ArpPattern::Count: break;
    }
    return "UP";
}

const char* SynthPerformance::arpGridLabel() const noexcept {
    switch (arpGrid_) {
        case GridResolution::Eighth: return "1/8";
        case GridResolution::Sixteenth: return "1/16";
        case GridResolution::ThirtySecond: return "1/32";
        case GridResolution::EighthTriplet: return "1/8T";
        case GridResolution::SixteenthTriplet: return "1/16T";
        case GridResolution::Count: break;
    }
    return "1/16";
}

std::uint32_t SynthPerformance::arpTicks() const noexcept {
    switch (arpGrid_) {
        case GridResolution::Eighth: return 48;
        case GridResolution::Sixteenth: return 24;
        case GridResolution::ThirtySecond: return 12;
        case GridResolution::EighthTriplet: return 32;
        case GridResolution::SixteenthTriplet: return 16;
        case GridResolution::Count: break;
    }
    return 24;
}

void SynthPerformance::setGatePercent(int percent) noexcept {
    gatePercent_ = std::clamp(percent, 10, 100);
}

NoteSet SynthPerformance::chordNotes(int midiNote, ChordType type) const noexcept {
    NoteSet result{};
    midiNote = std::clamp(midiNote, 0, 127);

    if (type == ChordType::User) {
        for (std::size_t i = 0; i < userIntervalCount_ && i < result.notes.size(); ++i) {
            const int note = midiNote + static_cast<int>(userIntervals_[i]);
            if (note < 0 || note > 127) continue;
            result.notes[result.count++] = static_cast<std::uint8_t>(note);
        }
    } else {
        const auto shape = shapeFor(type);
        for (std::size_t i = 0; i < shape.count && i < result.notes.size(); ++i) {
            const int note = midiNote + shape.intervals[i];
            if (note < 0 || note > 127) continue;
            result.notes[result.count++] = static_cast<std::uint8_t>(note);
        }
    }

    if (result.count == 0) {
        result.notes[0] = static_cast<std::uint8_t>(midiNote);
        result.count = 1;
    }
    return result;
}

NoteSet SynthPerformance::notesForRoot(int midiNote) const noexcept {
    if (mode_ == SynthPlayMode::Poly || mode_ == SynthPlayMode::Mono) {
        NoteSet one{};
        one.notes[0] = static_cast<std::uint8_t>(std::clamp(midiNote, 0, 127));
        one.count = 1;
        return one;
    }
    return chordNotes(midiNote, chordType_);
}

bool SynthPerformance::captureUserChord(const std::array<int, NoteSet::kMaxNotes>& midiNotes,
                                        std::size_t count) noexcept {
    count = std::min(count, midiNotes.size());
    if (count < 2) return false;

    std::array<int, NoteSet::kMaxNotes> sorted{};
    std::size_t valid = 0;
    for (std::size_t i = 0; i < count; ++i) {
        const int note = midiNotes[i];
        if (note < 0 || note > 127) continue;
        bool duplicate = false;
        for (std::size_t j = 0; j < valid; ++j) if (sorted[j] == note) duplicate = true;
        if (!duplicate) sorted[valid++] = note;
    }
    if (valid < 2) return false;

    for (std::size_t i = 1; i < valid; ++i) {
        const int value = sorted[i];
        std::size_t j = i;
        while (j > 0 && sorted[j - 1] > value) {
            sorted[j] = sorted[j - 1];
            --j;
        }
        sorted[j] = value;
    }
    const int root = sorted[0];
    userIntervalCount_ = std::min(valid, userIntervals_.size());
    userIntervals_.fill(0);
    for (std::size_t i = 0; i < userIntervalCount_; ++i) {
        userIntervals_[i] = static_cast<std::int8_t>(std::clamp(sorted[i] - root, -24, 48));
    }
    chordType_ = ChordType::User;
    return true;
}

} // namespace fm1
