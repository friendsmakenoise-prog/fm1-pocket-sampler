#include "fm1/Sequencer.h"

#include <cassert>
#include <cmath>
#include <iostream>

int main() {
    fm1::Sequencer seq;
    assert(std::abs(seq.bpm() - 90.0f) < 0.001f);
    assert(seq.track(0).length() == 16);
    assert(seq.grid(0) == fm1::GridResolution::Sixteenth);
    assert(seq.grid(1) == fm1::GridResolution::Sixteenth);
    assert(seq.grid(2) == fm1::GridResolution::Sixteenth);
    assert(seq.grid(3) == fm1::GridResolution::Sixteenth);
    assert(seq.ticksPerStep(0) == 24);
    assert(fm1::Sequencer::kPpqn == 96);

    seq.track(0).setLength(7);
    seq.track(1).setLength(12);
    seq.track(2).setLength(64);
    assert(seq.track(0).length() == 7);
    assert(seq.track(1).length() == 12);
    assert(seq.track(2).length() == 64);
    assert(seq.track(3).length() == 16);
    assert(seq.track(4).length() == 16);

    seq.track(0).setEvent(3, 11, 96);
    const auto& event = seq.track(0).event(3);
    assert(event.active);
    assert(event.sliceIndex == 11);
    assert(event.velocity == 96);
    assert(!event.freeTiming);

    seq.track(0).clearEvent(3);
    assert(!seq.track(0).event(3).active);

    seq.track(1).setMuted(true);
    assert(seq.track(1).muted());

    seq.setBpm(120.0f);
    const double expectedTick = 44100.0 * 60.0 / (120.0 * 96.0);
    assert(std::abs(seq.framesPerTick(44100) - expectedTick) < 0.001);
    assert(std::abs(seq.framesPerStep(44100, 0) - expectedTick * 24.0) < 0.001);

    // v0.5.0: fourth sequencer lane is reserved for the FM synth.
    seq.track(3).setLength(16);
    seq.setGrid(3, fm1::GridResolution::Sixteenth);
    seq.setSwing(3, 57.0f);
    seq.track(3).setEvent(0, 12, 105);
    assert(seq.track(3).event(0).active);
    assert(seq.track(3).event(0).sliceIndex == 12);
    assert(seq.track(3).event(0).noteCount == 0);
    assert(std::abs(seq.swing(3) - 57.0f) < 0.001f);

    // v0.5.1: the FM lane can carry a compact chord event without changing
    // the sampler lanes' one-chop-per-step representation.
    std::array<std::uint8_t, fm1::StepEvent::kMaxPolyNotes> chord{60, 63, 67, 70, 0, 0};
    seq.track(3).setPolyEvent(4, chord, 4, 112, 68, 5, true, 101);
    const auto& chordEvent = seq.track(3).event(4);
    assert(chordEvent.active);
    assert(chordEvent.noteCount == 4);
    assert(chordEvent.notes[0] == 60 && chordEvent.notes[3] == 70);
    assert(chordEvent.gatePercent == 68);
    assert(chordEvent.freeTiming && chordEvent.rawTick == 101);

    const auto fmQuantized = seq.quantizeTrack(3);
    assert(fmQuantized.activeAfter >= 1);
    bool foundChord = false;
    for (std::size_t i = 0; i < seq.track(3).length(); ++i) {
        const auto& e = seq.track(3).event(i);
        if (e.active && e.noteCount == 4) {
            foundChord = true;
            assert(e.notes[0] == 60 && e.notes[3] == 70);
            assert(e.gatePercent == 68);
            assert(!e.freeTiming);
        }
    }
    assert(foundChord);

    // v0.5.3: printed arpeggios live on an independent tick-resolution lane,
    // so a 1/32 arp is not forced onto the FM track's visible step grid.
    auto& arpLane = seq.synthTickLane();
    assert(arpLane.size() == 0);
    assert(arpLane.upsertSingle(0, 12, 60, 100, 40));
    assert(arpLane.upsertSingle(12, 12, 63, 101, 55));
    assert(arpLane.upsertSingle(24, 12, 67, 102, 75));
    assert(arpLane.size() == 3);
    assert(arpLane.event(1).tick == 12);
    assert(arpLane.event(1).notes[0] == 63);
    assert(arpLane.event(1).unitTicks == 12);
    // Exact-tick overdub replaces that generated note but keeps its neighbours.
    assert(arpLane.upsertSingle(12, 12, 65, 120, 130));
    assert(arpLane.size() == 3);
    assert(arpLane.event(1).notes[0] == 65);
    assert(arpLane.event(1).gatePercent == 130);
    // Individual note length can exceed one rhythmic unit for legato overlap.
    arpLane.eventMutable(1).gatePercent = 180;
    assert(arpLane.event(1).gatePercent == 180);
    arpLane.eraseRange(10, 20);
    assert(arpLane.size() == 2);
    assert(arpLane.event(0).tick == 0 && arpLane.event(1).tick == 24);
    arpLane.clearAll();
    assert(arpLane.size() == 0);

    // v0.8.0 phrase recording expands step-event note length to a full 64-step pattern.
    seq.track(3).setPolyEvent(6, chord, 4, 100, 175);
    assert(seq.track(3).event(6).gatePercent == 175);
    seq.track(3).setEventGatePercent(6, 999);
    assert(seq.track(3).event(6).gatePercent == 999);
    seq.track(3).setEventGatePercent(6, 99999);
    assert(seq.track(3).event(6).gatePercent == fm1::StepEvent::kMaxGatePercent);

    // v0.4.2: grid is track-local. Changing C for hi-hats must not touch A/B.
    seq.setGrid(0, fm1::GridResolution::Eighth);
    seq.setGrid(1, fm1::GridResolution::EighthTriplet);
    seq.setGrid(2, fm1::GridResolution::ThirtySecond);
    assert(seq.ticksPerStep(0) == 48);
    assert(seq.ticksPerStep(1) == 32);
    assert(seq.ticksPerStep(2) == 12);
    assert(seq.grid(0) == fm1::GridResolution::Eighth);
    assert(seq.grid(1) == fm1::GridResolution::EighthTriplet);
    assert(seq.grid(2) == fm1::GridResolution::ThirtySecond);

    // Pattern duration follows each track's own step resolution.
    seq.track(0).setLength(16);
    seq.track(1).setLength(12);
    seq.track(2).setLength(32);
    assert(seq.patternTicks(0) == 16U * 48U); // 2 bars of 1/8
    assert(seq.patternTicks(1) == 12U * 32U); // 1 bar of 1/8T
    assert(seq.patternTicks(2) == 32U * 12U); // 1 bar of 1/32

    // Swing is also track-local. Triplet B ignores stored swing in playback.
    seq.setSwing(0, 54.0f);
    seq.setSwing(1, 70.0f);
    seq.setSwing(2, 66.6667f);
    assert(std::abs(seq.swing(0) - 54.0f) < 0.001f);
    assert(std::abs(seq.swing(1) - 70.0f) < 0.001f);
    assert(std::abs(seq.swing(2) - 66.6667f) < 0.001f);
    assert(seq.swingApplies(0));
    assert(!seq.swingApplies(1));
    assert(seq.swingApplies(2));
    assert(seq.swingDelayTicks(1, 1) == 0);
    // 1/32 pair = 24 ticks; 66.6667% delays odd steps by ~4 ticks.
    assert(seq.swingDelayTicks(2, 1) == 4);
    assert(seq.gridStepTick(2, 1) == 16);

    // Restore A to the v0.4 quantize test setup.
    seq.setGrid(0, fm1::GridResolution::Sixteenth);
    seq.setSwing(0, 66.6667f);
    seq.track(0).setLength(16);
    seq.track(0).clearAll();

    // FREE timing retains raw performance location. Event is stored in step 3
    // (zero-based 2) but actually happened at transport tick 65.
    seq.track(0).setEvent(2, 5, 100, 17, true, 65);
    assert(seq.track(0).event(2).freeTiming);
    assert(seq.eventTick(0, 2, seq.track(0).event(2)) == 65);

    const auto qr = seq.quantizeTrack(0);
    // With 66.7% 1/16 swing, tick 65 is closer to swung step 4 (tick 80)
    // than step 3 (tick 48), so it moves and the old slot is cleared.
    assert(qr.activeBefore == 1);
    assert(qr.activeAfter == 1);
    assert(qr.moved == 1);
    assert(!seq.track(0).event(2).active);
    assert(seq.track(0).event(3).active);
    assert(!seq.track(0).event(3).freeTiming);
    assert(seq.track(0).event(3).timingTicks == 0);
    assert(seq.track(0).event(3).rawTick == 0);

    // Quantized A events follow A's swing only; changing C cannot move them.
    assert(seq.eventTick(0, 3, seq.track(0).event(3)) == 80);
    seq.setSwing(2, 50.0f);
    seq.setGrid(2, fm1::GridResolution::Eighth);
    assert(seq.eventTick(0, 3, seq.track(0).event(3)) == 80);

    // Crucial post-record workflow: change THIS track's grid after FREE record,
    // then APPLY Q. Raw timing stays at tick 65 until quantize, rather than being
    // reinterpreted through the new grid first.
    seq.track(0).clearAll();
    seq.setGrid(0, fm1::GridResolution::Sixteenth);
    seq.setSwing(0, 50.0f);
    seq.track(0).setEvent(2, 7, 101, 17, true, 65);
    assert(seq.eventTick(0, 2, seq.track(0).event(2)) == 65);
    seq.setGrid(0, fm1::GridResolution::ThirtySecond);
    assert(seq.eventTick(0, 2, seq.track(0).event(2)) == 65);
    const auto qrGridChange = seq.quantizeTrack(0);
    assert(qrGridChange.activeAfter == 1);
    // 1/32 straight grid points around 65 are 60 and 72; 60 wins.
    assert(seq.track(0).event(5).active);
    assert(!seq.track(0).event(2).active);

    // Quantizing a shortened pattern must not erase dormant events above length.
    seq.track(2).clearAll();
    seq.track(2).setLength(8);
    seq.track(2).setEvent(20, 2, 90, 3, true, 123);
    seq.track(2).setEvent(2, 3, 91, 5, true, 29);
    (void)seq.quantizeTrack(2);
    assert(seq.track(2).event(20).active);
    assert(seq.track(2).event(20).freeTiming);
    assert(seq.track(2).event(20).rawTick == 123);

    // v0.7.0: DOUBLE duplicates the current musical pattern, including
    // FREE raw timing, while HALF destructively keeps the first half.
    fm1::Sequencer toolsSeq;
    toolsSeq.setGrid(0, fm1::GridResolution::Sixteenth);
    toolsSeq.track(0).setLength(8);
    toolsSeq.track(0).setEvent(1, 3, 101);
    toolsSeq.track(0).setEvent(6, 4, 99, 5, true, 149);
    assert(toolsSeq.canDoubleTrackPattern(0));
    assert(toolsSeq.doubleTrackPattern(0));
    assert(toolsSeq.track(0).length() == 16);
    assert(toolsSeq.track(0).event(9).active && toolsSeq.track(0).event(9).sliceIndex == 3);
    assert(toolsSeq.track(0).event(14).active && toolsSeq.track(0).event(14).sliceIndex == 4);
    assert(toolsSeq.track(0).event(14).freeTiming);
    assert(toolsSeq.track(0).event(14).rawTick == 149 + 8 * 24);
    assert(toolsSeq.halveTrackPattern(0));
    assert(toolsSeq.track(0).length() == 8);
    assert(!toolsSeq.track(0).event(9).active);
    assert(!toolsSeq.track(0).event(14).active);

    // Odd lengths deliberately refuse HALF rather than guessing whether the
    // musician intended floor/ceil behaviour.
    toolsSeq.track(0).setLength(7);
    assert(!toolsSeq.halveTrackPattern(0));

    // FM printed-ARP events follow the pattern transform as well as step notes.
    toolsSeq.track(3).clearAll();
    toolsSeq.synthTickLane().clearAll();
    toolsSeq.setGrid(3, fm1::GridResolution::Sixteenth);
    toolsSeq.track(3).setLength(8);
    toolsSeq.track(3).setPolyEvent(2, chord, 4, 100, 80);
    assert(toolsSeq.synthTickLane().upsertSingle(12, 12, 60, 100, 50));
    assert(toolsSeq.doubleTrackPattern(3));
    assert(toolsSeq.track(3).length() == 16);
    assert(toolsSeq.track(3).event(10).active);
    assert(toolsSeq.synthTickLane().size() == 2);
    assert(toolsSeq.synthTickLane().event(1).tick == 12 + 8 * 24);
    assert(toolsSeq.halveTrackPattern(3));
    assert(toolsSeq.track(3).length() == 8);
    assert(toolsSeq.synthTickLane().size() == 1);
    assert(toolsSeq.synthTickLane().event(0).tick == 12);

    // Hardware-minded clamps.
    seq.track(0).setLength(0);
    seq.track(1).setLength(999);
    assert(seq.track(0).length() == 1);
    assert(seq.track(1).length() == 64);
    seq.setBpm(5.0f);
    assert(std::abs(seq.bpm() - fm1::Sequencer::kMinBpm) < 0.001f);
    seq.setSwing(0, 99.0f);
    assert(std::abs(seq.swing(0) - fm1::Sequencer::kMaxSwing) < 0.001f);
    // Clamping A must not alter B/C swing.
    assert(std::abs(seq.swing(1) - 70.0f) < 0.001f);
    assert(std::abs(seq.swing(2) - 50.0f) < 0.001f);

    std::cout << "Sequencer tests passed\n";
    return 0;
}
