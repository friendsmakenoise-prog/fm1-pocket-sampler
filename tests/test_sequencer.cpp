#include "fm1/Sequencer.h"

#include <cassert>
#include <cmath>
#include <iostream>

int main() {
    fm1::Sequencer seq;
    assert(std::abs(seq.bpm() - 90.0f) < 0.001f);
    assert(seq.track(0).length() == 16);
    assert(seq.grid() == fm1::GridResolution::Sixteenth);
    assert(seq.ticksPerStep() == 24);
    assert(fm1::Sequencer::kPpqn == 96);

    seq.track(0).setLength(7);
    seq.track(1).setLength(12);
    seq.track(2).setLength(64);
    assert(seq.track(0).length() == 7);
    assert(seq.track(1).length() == 12);
    assert(seq.track(2).length() == 64);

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
    assert(std::abs(seq.framesPerStep(44100) - expectedTick * 24.0) < 0.001);

    // Grid lengths are defined in transport ticks rather than being tied to BPM.
    seq.setGrid(fm1::GridResolution::Eighth);
    assert(seq.ticksPerStep() == 48);
    seq.setGrid(fm1::GridResolution::ThirtySecond);
    assert(seq.ticksPerStep() == 12);
    seq.setGrid(fm1::GridResolution::EighthTriplet);
    assert(seq.ticksPerStep() == 32);
    seq.setGrid(fm1::GridResolution::SixteenthTriplet);
    assert(seq.ticksPerStep() == 16);
    seq.setGrid(fm1::GridResolution::Sixteenth);

    // Swing delays odd straight-grid steps. At ~66.7%, a 1/16 offbeat is 8 ticks late.
    seq.setSwing(66.6667f);
    assert(seq.swingDelayTicks(0) == 0);
    assert(seq.swingDelayTicks(1) == 8);
    assert(seq.gridStepTick(0, 1) == 32);

    // FREE timing is preserved until post-record quantize is explicitly applied.
    seq.track(0).setLength(16);
    seq.track(0).clearAll();
    seq.track(0).setEvent(2, 5, 100, 17, true); // raw tick 65
    assert(seq.track(0).event(2).freeTiming);
    assert(seq.eventTick(0, 2, seq.track(0).event(2)) == 65);

    const auto qr = seq.quantizeTrack(0);
    // With 66.7% swing, S06 at tick 65 is closer to swung step 4 (tick 80)
    // than straight/even step 3 (tick 48), so it moves and the old slot is cleared.
    assert(qr.activeBefore == 1);
    assert(qr.activeAfter == 1);
    assert(qr.moved == 1);
    assert(!seq.track(0).event(2).active);
    assert(seq.track(0).event(3).active);
    assert(!seq.track(0).event(3).freeTiming);
    assert(seq.track(0).event(3).timingTicks == 0);

    // Quantized events continue to follow the live swing setting.
    seq.setSwing(50.0f);
    assert(seq.eventTick(0, 3, seq.track(0).event(3)) == 72);
    seq.setSwing(66.6667f);
    assert(seq.eventTick(0, 3, seq.track(0).event(3)) == 80);

    // Triplet grids are already offset by construction, so straight-grid swing is not added.
    seq.setGrid(fm1::GridResolution::SixteenthTriplet);
    assert(!seq.swingApplies());
    assert(seq.swingDelayTicks(1) == 0);
    seq.setGrid(fm1::GridResolution::Sixteenth);

    // Quantizing a shortened pattern must not erase dormant events above its current length.
    seq.track(2).clearAll();
    seq.track(2).setLength(8);
    seq.track(2).setEvent(20, 2, 90, 3, true);
    seq.track(2).setEvent(2, 3, 91, 5, true);
    (void)seq.quantizeTrack(2);
    assert(seq.track(2).event(20).active);
    assert(seq.track(2).event(20).freeTiming);

    // Hardware-minded clamps.
    seq.track(0).setLength(0);
    seq.track(1).setLength(999);
    assert(seq.track(0).length() == 1);
    assert(seq.track(1).length() == 64);
    seq.setBpm(5.0f);
    assert(std::abs(seq.bpm() - fm1::Sequencer::kMinBpm) < 0.001f);
    seq.setSwing(99.0f);
    assert(std::abs(seq.swing() - fm1::Sequencer::kMaxSwing) < 0.001f);

    std::cout << "Sequencer tests passed\n";
    return 0;
}
