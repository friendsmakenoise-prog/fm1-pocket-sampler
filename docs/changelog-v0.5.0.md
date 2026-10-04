# v0.5.0 — Dual-Personality Groovebox

v0.5 introduces the first integrated FM-synth personality while preserving the v0.3.0 Playable Groovebox Checkpoint and all sampler workflows established through v0.4.2.

## HOME

- HOME is now a real two-way menu: **SAMPLER** / **SYNTH**.
- SAMPLER is rendered with the B-Boy graffiti language.
- SYNTH uses a procedural neon / futurist-80s visual language so it does not require a large bitmap asset on eventual hardware.
- SELECT chooses a personality and SEL enters it.
- Global PLAY/STOP, BPM and click remain shared while HOME is open.

## SYNTH

- Added portable `FmSynth` module.
- 6 FM operators, 32 DX7/msfa routing topologies, 12 voices.
- Feedback, LFO, four-stage operator envelopes, mono/poly, synth output level.
- Operator level, coarse, fine and detune editing.
- Eight curated starter patches for desktop workflow testing.
- ENV, LFO and GLO now become meaningful synth pages.
- Synth keybed is live outside SEQ; OCT-/OCT+ shift octave.
- STOP is a hard synth panic as part of the global transport rule.

## Fourth sequencer lane

- Portable sequencer now owns four lanes: A / B / C / FM.
- FM lane keeps its own length, grid, swing, mute state and events.
- FM notes use the same live QNTZ / FREE / CURR modes and destructive APPLY-Q workflow as sampler events.
- FM step playback currently uses a compact fixed gate of 75% of the lane step; explicit gate-length editing is future work.
- BPM, 96-PPQN transport and click remain global.

## Engine fidelity note

The v0.5 desktop FM engine is a lightweight integration/preview core. Its algorithm-routing topology follows the Apache-licensed Google msfa lineage identified in the stock FM-1 firmware, but the oscillator/envelope implementation is not yet the stock FM-1 fixed-point code and should not be treated as bit-exact DX7/stock-FM-1 emulation. A source-level fixed-point/msfa hardware integration, patch/SysEx fidelity and resource benchmarking remain later milestones.
