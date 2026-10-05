# v0.7.5 — Drum Performance Mutes / Version 7 Complete

- Adds a dedicated PAD MUTE performance mode to the DRUM page.
- OCT+ toggles PAD MUTE on/off while on DRUM.
- In PAD MUTE mode, the first 16 playable keys toggle mute/live for Drum Pads/Lanes 01–16 instead of auditioning samples.
- Drum lane mute is non-destructive: events remain in the pattern and existing sample/cymbal tails are not cut.
- Manual pad audition remains available outside PAD MUTE mode even when a sequencer lane is muted.
- Mute state lives in the portable `DrumLane` representation and survives pattern HALF/DOUBLE plus destructive record clears.
- Sequencer Undo restores drum pattern data without rewinding the performer's current 16-lane mute mix.
- Drum screen and desktop keybed show lane mute state clearly.
- Hardware cost is 16 small boolean mute states plus one branch per drum lane during sequencer playback; no new audio buffer or DSP processor is added.
- v0.7.4 duck/ARP control refinements, v0.7.3 Quick FX Return, v0.7.2 assignable duck source, v0.7.1 mixer mutes/input safety and v0.7.0 sequencer tools/undo remain intact.
