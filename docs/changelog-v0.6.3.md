# v0.6.3 — HOME Input Safety

Small control-routing maintenance release on top of v0.6.2.

- HOME is now a strict safe-navigation state.
- SELECT still chooses SAMPLER / SYNTH / DRUM / MIXER.
- SEL/Enter still enters the highlighted area.
- MASTER and global PLAY/STOP remain active on HOME.
- K1–K4, PRESETS, ALGORITHM, OCT-/OCT+, FX, ENV, LFO, EDIT, GLO, ARP, SEQ, REC and SAVE no longer alter the previously active instrument while HOME is displayed.
- Backspace/manual-chop undo is also blocked on HOME.
- No audio-engine, sequencer, Drum or Mixer-FX behaviour changes from v0.6.2.
