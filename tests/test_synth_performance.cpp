#include "fm1/SynthPerformance.h"

#include <array>
#include <cassert>
#include <iostream>
#include <string>

int main() {
    fm1::SynthPerformance perf;
    assert(perf.mode() == fm1::SynthPlayMode::Poly);
    assert(perf.chordType() == fm1::ChordType::Single);
    assert(perf.arpTicks() == 24);
    assert(perf.gatePercent() == 75);

    auto notes = perf.notesForRoot(60);
    assert(notes.count == 1 && notes.notes[0] == 60);

    perf.setMode(fm1::SynthPlayMode::Mono);
    assert(std::string(perf.modeLabel()) == "MONO");
    notes = perf.notesForRoot(48);
    assert(notes.count == 1 && notes.notes[0] == 48);

    perf.setMode(fm1::SynthPlayMode::Chord);
    perf.setChordType(fm1::ChordType::Min7);
    notes = perf.notesForRoot(60);
    assert(notes.count == 4);
    assert(notes.notes[0] == 60);
    assert(notes.notes[1] == 63);
    assert(notes.notes[2] == 67);
    assert(notes.notes[3] == 70);

    perf.setArpGrid(fm1::GridResolution::EighthTriplet);
    assert(perf.arpTicks() == 32);
    perf.setGatePercent(3);
    assert(perf.gatePercent() == 10);
    perf.setGatePercent(150);
    assert(perf.gatePercent() == 100);

    std::array<int, fm1::NoteSet::kMaxNotes> custom{60, 63, 67, 74, -1, -1};
    assert(perf.captureUserChord(custom, 4));
    assert(perf.chordType() == fm1::ChordType::User);
    assert(perf.userIntervalCount() == 4);
    assert(perf.userIntervals()[0] == 0);
    assert(perf.userIntervals()[1] == 3);
    assert(perf.userIntervals()[2] == 7);
    assert(perf.userIntervals()[3] == 14);
    notes = perf.notesForRoot(65);
    assert(notes.count == 4);
    assert(notes.notes[0] == 65);
    assert(notes.notes[1] == 68);
    assert(notes.notes[2] == 72);
    assert(notes.notes[3] == 79);

    std::cout << "Synth performance tests passed\n";
    return 0;
}
