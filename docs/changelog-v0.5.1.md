# v0.5.1 — Synth Performance + Poly Sequencing

## Added

- SYNTH PERFORMANCE page behind the physical ARP button.
- POLY / CHORD / ARP performance modes.
- Chord presets: SINGLE, MAJOR, MINOR, 7, MAJ7, MIN7, SUS2, SUS4 and OCT.
- USER chord capture from 2–6 held notes (POLY + SEL).
- ARP UP / DOWN / UPDN / RND patterns.
- 1/8, 1/16, 1/32, 1/8T and 1/16T arp rates plus 10–100% gate.
- ARP uses the global BPM/96-PPQN clock when transport is running and a same-tempo local clock when transport is stopped.
- One-finger chord arpeggiation by applying the selected chord shape to held roots.
- FM sequencer events can store up to six absolute MIDI notes with shared velocity, gate and timing.
- POLY step-entry can add/toggle notes on one step; live overdub merges notes landing on the same destination step.
- CHORD recording writes the actual expanded pitches, not a chord-mode reference.

## Quantize behaviour

Poly FM events remain one timed event. FREE timing, live QNTZ and APPLY Q move the chord as a unit; chord tones are never independently shifted by quantize. Collision handling remains event-level.

## Compatibility

A/B/C sampler sequence events retain the existing one-chop-per-step representation and protected v0.3.0 workflow. v0.5.0 single-note FM events still have an in-memory playback fallback.
