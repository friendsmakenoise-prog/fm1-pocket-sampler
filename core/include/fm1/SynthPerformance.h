#pragma once

#include "fm1/Sequencer.h"

#include <array>
#include <cstddef>
#include <cstdint>

namespace fm1 {

enum class SynthPlayMode : std::uint8_t { Poly = 0, Mono, Chord, Arp, Count };
enum class ChordType : std::uint8_t {
    Single = 0,
    Major,
    Minor,
    Dom7,
    Maj7,
    Min7,
    Sus2,
    Sus4,
    Octave,
    User,
    Count
};
enum class ArpPattern : std::uint8_t { Up = 0, Down, UpDown, Random, Count };

struct NoteSet {
    static constexpr std::size_t kMaxNotes = 6;
    std::array<std::uint8_t, kMaxNotes> notes{};
    std::uint8_t count = 0;
};

class SynthPerformance {
public:
    void setMode(SynthPlayMode mode) noexcept { mode_ = mode; }
    [[nodiscard]] SynthPlayMode mode() const noexcept { return mode_; }
    [[nodiscard]] const char* modeLabel() const noexcept;

    void setChordType(ChordType type) noexcept { chordType_ = type; }
    [[nodiscard]] ChordType chordType() const noexcept { return chordType_; }
    [[nodiscard]] const char* chordLabel() const noexcept;

    void setArpPattern(ArpPattern pattern) noexcept { arpPattern_ = pattern; }
    [[nodiscard]] ArpPattern arpPattern() const noexcept { return arpPattern_; }
    [[nodiscard]] const char* arpPatternLabel() const noexcept;

    void setArpGrid(GridResolution grid) noexcept { arpGrid_ = grid; }
    [[nodiscard]] GridResolution arpGrid() const noexcept { return arpGrid_; }
    [[nodiscard]] const char* arpGridLabel() const noexcept;
    [[nodiscard]] std::uint32_t arpTicks() const noexcept;

    void setGatePercent(int percent) noexcept;
    [[nodiscard]] int gatePercent() const noexcept { return gatePercent_; }

    [[nodiscard]] NoteSet notesForRoot(int midiNote) const noexcept;
    bool captureUserChord(const std::array<int, NoteSet::kMaxNotes>& midiNotes,
                          std::size_t count) noexcept;
    [[nodiscard]] const std::array<std::int8_t, NoteSet::kMaxNotes>& userIntervals() const noexcept {
        return userIntervals_;
    }
    [[nodiscard]] std::size_t userIntervalCount() const noexcept { return userIntervalCount_; }
    void setUserIntervals(const std::array<std::int8_t, NoteSet::kMaxNotes>& intervals,
                          std::size_t count) noexcept {
        userIntervals_ = intervals;
        userIntervalCount_ = count > NoteSet::kMaxNotes ? NoteSet::kMaxNotes : count;
    }

private:
    [[nodiscard]] NoteSet chordNotes(int midiNote, ChordType type) const noexcept;

    SynthPlayMode mode_ = SynthPlayMode::Poly;
    ChordType chordType_ = ChordType::Single;
    ArpPattern arpPattern_ = ArpPattern::Up;
    GridResolution arpGrid_ = GridResolution::Sixteenth;
    int gatePercent_ = 75;
    std::array<std::int8_t, NoteSet::kMaxNotes> userIntervals_{0, 3, 7, 10, 0, 0};
    std::size_t userIntervalCount_ = 4;
};

} // namespace fm1
