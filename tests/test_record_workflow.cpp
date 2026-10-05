#include "fm1/RecordWorkflow.h"

#include <cassert>
#include <cstring>
#include <iostream>

int main() {
    fm1::RecordWorkflow workflow;

    assert(workflow.recordMode() == fm1::SequenceRecordMode::Off);
    assert(workflow.clickDivision() == fm1::ClickDivision::Eighth);
    workflow.cycleRecordMode();
    assert(workflow.recordMode() == fm1::SequenceRecordMode::Record);
    workflow.cycleRecordMode();
    assert(workflow.recordMode() == fm1::SequenceRecordMode::Overdub);
    workflow.cycleRecordMode();
    assert(workflow.recordMode() == fm1::SequenceRecordMode::Wait);
    workflow.cycleRecordMode();
    assert(workflow.recordMode() == fm1::SequenceRecordMode::Off);
    assert(workflow.clickDivision() == fm1::ClickDivision::Eighth);

    workflow.setCountInBars(fm1::CountInBars::One);
    assert(workflow.countInTicks() == 4ULL * fm1::Sequencer::kPpqn);
    workflow.setCountInBars(fm1::CountInBars::Two);
    assert(workflow.countInTicks() == 8ULL * fm1::Sequencer::kPpqn);

    workflow.setClickDivision(fm1::ClickDivision::Quarter);
    assert(workflow.clickTicks() == 96);
    workflow.setClickDivision(fm1::ClickDivision::Eighth);
    assert(workflow.clickTicks() == 48);
    workflow.setClickDivision(fm1::ClickDivision::Sixteenth);
    assert(workflow.clickTicks() == 24);
    workflow.setClickDivision(fm1::ClickDivision::EighthTriplet);
    assert(workflow.clickTicks() == 32);
    workflow.setClickDivision(fm1::ClickDivision::SixteenthTriplet);
    assert(workflow.clickTicks() == 16);

    assert(fm1::RecordWorkflow::shouldAutoOverdub(fm1::SequenceRecordMode::Record, 384, 384));
    assert(!fm1::RecordWorkflow::shouldAutoOverdub(fm1::SequenceRecordMode::Overdub, 384, 384));
    assert(!fm1::RecordWorkflow::shouldAutoOverdub(fm1::SequenceRecordMode::Record, 0, 384));

    // v0.8.0: held synth notes retain actual phrase duration rather than the
    // current fixed arp gate. A 36-tick hold on a 24-tick step is 150%.
    assert(fm1::RecordWorkflow::heldGatePercent(36.0, 24) == 150);
    assert(fm1::RecordWorkflow::heldGatePercent(2.0, 24) == fm1::StepEvent::kMinGatePercent);
    assert(fm1::RecordWorkflow::heldGatePercent(999999.0, 24) == fm1::StepEvent::kMaxGatePercent);

    assert(std::strcmp(workflow.clickDivisionLabel(), "1/16T") == 0);
    std::cout << "record workflow tests passed\n";
    return 0;
}
