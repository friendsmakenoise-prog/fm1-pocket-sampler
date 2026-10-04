#include "fm1/FmSynth.h"

#include <algorithm>
#include <cassert>
#include <cmath>
#include <iostream>
#include <vector>

int main() {
    fm1::FmSynth synth(44100);
    assert(synth.sampleRate() == 44100);
    assert(synth.patch().algorithm >= 0 && synth.patch().algorithm < 32);

    synth.setAlgorithm(99);
    assert(synth.patch().algorithm == 31);
    synth.setFeedback(-5);
    assert(synth.patch().feedback == 0);
    synth.setOperatorLevel(0, 120);
    assert(synth.patch().op[0].outputLevel == 99);
    synth.setOperatorDetune(0, -20);
    assert(synth.patch().op[0].detune == -7);

    synth.setFactoryPatch(1);
    assert(synth.factoryPatchIndex() == 1);
    synth.noteOn(60, 1.0f);
    std::vector<float> buffer(4096, 0.0f);
    synth.renderAdd(buffer.data(), static_cast<unsigned int>(buffer.size()));
    const float peak = *std::max_element(buffer.begin(), buffer.end(), [](float a, float b) {
        return std::abs(a) < std::abs(b);
    });
    assert(std::abs(peak) > 0.00001f);

    synth.noteOff(60);
    std::fill(buffer.begin(), buffer.end(), 0.0f);
    synth.renderAdd(buffer.data(), static_cast<unsigned int>(buffer.size()));

    synth.setMonophonic(true);
    synth.noteOn(60, 0.8f);
    synth.noteOn(64, 0.8f);
    synth.panic();

    std::cout << "FM synth tests passed\n";
    return 0;
}
