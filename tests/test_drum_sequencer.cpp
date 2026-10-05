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

    // v0.7.5: each drum lane has a non-destructive performance mute.
    assert(!kick.muted());
    kick.toggleMuted();
    assert(kick.muted());
    kick.setMuted(false);
    assert(!kick.muted());
    drums.lane(0).setMuted(true);
    drums.lane(5).setMuted(true);
    assert(drums.muteMask() == static_cast<std::uint16_t>((1U << 0) | (1U << 5)));
    drums.setMuteMask(static_cast<std::uint16_t>(1U << 2));
    assert(!drums.lane(0).muted() && drums.lane(2).muted() && !drums.lane(5).muted());
    drums.setMuteMask(0);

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

    // v0.7.0: pattern DOUBLE/HALF operates on all 16 lanes together.
    fm1::DrumPattern toolsDrums;
    auto& toolsKick = toolsDrums.lane(0);
    auto& toolsHat = toolsDrums.lane(5);
    toolsKick.setGrid(fm1::GridResolution::Sixteenth);
    toolsHat.setGrid(fm1::GridResolution::ThirtySecond);
    assert(toolsKick.upsertTick(24, 120, toolsDrums.patternTicks()));
    assert(toolsHat.upsertTick(12, 90, toolsDrums.patternTicks()));
    assert(toolsDrums.canDoublePattern());
    assert(toolsDrums.doublePattern());
    assert(toolsDrums.bars() == 2);
    assert(toolsKick.size() == 2 && toolsKick.event(1).tick == 24 + 384);
    assert(toolsHat.size() == 2 && toolsHat.event(1).tick == 12 + 384);
    assert(toolsDrums.doublePattern());
    assert(toolsDrums.bars() == 4);
    assert(!toolsDrums.canDoublePattern());
    assert(!toolsDrums.doublePattern());
    assert(toolsDrums.halvePattern());
    assert(toolsDrums.bars() == 2);
    assert(toolsDrums.halvePattern());
    assert(toolsDrums.bars() == 1);
    assert(toolsKick.size() == 1 && toolsKick.event(0).tick == 24);
    assert(toolsHat.size() == 1 && toolsHat.event(0).tick == 12);
    assert(!toolsDrums.halvePattern());

    // Performance mute state survives pattern transforms and destructive REC clears.
    toolsKick.setMuted(true);
    assert(toolsKick.muted());
    toolsDrums.setBars(2);
    assert(toolsDrums.doublePattern());
    assert(toolsKick.muted());
    assert(toolsDrums.halvePattern());
    assert(toolsKick.muted());
    toolsDrums.clearAll();
    assert(toolsKick.size() == 0);
    assert(toolsKick.muted());
    toolsKick.setMuted(false);

    // Three-bar patterns are valid manually but do not have a clean HALF.
    toolsDrums.setBars(3);
    assert(!toolsDrums.halvePattern());

    drums.clearAll();
    assert(kick.size() == 0 && hat.size() == 0);

    std::cout << "Drum sequencer tests passed\n";
    return 0;
}
