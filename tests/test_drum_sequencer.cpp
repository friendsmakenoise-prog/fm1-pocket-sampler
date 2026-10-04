#include "fm1/DrumSequencer.h"

#include <cassert>
#include <cmath>
#include <iostream>

int main() {
    fm1::DrumPattern drums;
    assert(drums.bars() == 1);
    assert(drums.patternTicks() == 384);

    auto& kick = drums.lane(0);
    auto& hat = drums.lane(5);
    kick.setGrid(fm1::GridResolution::Eighth);
    hat.setGrid(fm1::GridResolution::Sixteenth);
    assert(kick.stepsForPattern(drums.patternTicks()) == 8);
    assert(hat.stepsForPattern(drums.patternTicks()) == 16);

    // Different pads can trigger on the same master-clock tick: true drum polyphony.
    assert(kick.upsertTick(0, 120, drums.patternTicks()));
    assert(hat.upsertTick(0, 90, drums.patternTicks()));
    assert(kick.event(0).tick == 0);
    assert(hat.event(0).tick == 0);

    // Per-pad grids are independent.
    hat.setGrid(fm1::GridResolution::ThirtySecond);
    assert(hat.ticksPerStep() == 12);
    assert(kick.ticksPerStep() == 48);
    assert(hat.stepsForPattern(drums.patternTicks()) == 32);

    // Per-pad swing is independent; triplets deliberately do not apply swing.
    kick.setSwing(62.5f);
    assert(kick.swingApplies());
    assert(kick.swingDelayTicks(1) == 12);
    hat.setGrid(fm1::GridResolution::SixteenthTriplet);
    hat.setSwing(70.0f);
    assert(!hat.swingApplies());
    assert(hat.swingDelayTicks(1) == 0);

    // Four bars still fit the fixed no-allocation event representation at 1/32.
    drums.setBars(4);
    hat.setGrid(fm1::GridResolution::ThirtySecond);
    assert(drums.patternTicks() == 1536);
    assert(hat.stepsForPattern(drums.patternTicks()) == 128);
    for (std::size_t step = 0; step < 128; ++step)
        assert(hat.upsertTick(static_cast<std::uint16_t>(hat.gridStepTick(step, drums.patternTicks())), 100,
                             drums.patternTicks()));
    assert(hat.size() == 128);

    // Quantize affects only the selected pad lane.
    kick.clearAll();
    kick.setGrid(fm1::GridResolution::Sixteenth);
    kick.setSwing(50.0f);
    assert(kick.upsertTick(29, 110, drums.patternTicks()));
    const auto q = kick.quantize(drums.patternTicks());
    assert(q.activeBefore == 1 && q.activeAfter == 1 && q.moved == 1);
    assert(kick.event(0).tick == 24);
    assert(hat.size() == 128);

    drums.clearAll();
    assert(kick.size() == 0 && hat.size() == 0);

    std::cout << "Drum sequencer tests passed\n";
    return 0;
}
